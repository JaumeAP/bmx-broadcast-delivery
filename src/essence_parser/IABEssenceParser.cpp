/*
 * Copyright (C) 2023, Dolby Laboratories
 * All Rights Reserved.
 *
 * Author: Markus Pfundstein
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 *     * Redistributions of source code must retain the above copyright notice,
 *       this list of conditions and the following disclaimer.
 *     * Redistributions in binary form must reproduce the above copyright
 *       notice, this list of conditions and the following disclaimer in the
 *       documentation and/or other materials provided with the distribution.
 *     * Neither the name of the British Broadcasting Corporation nor the names
 *       of its contributors may be used to endorse or promote products derived
 *       from this software without specific prior written permission.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <bmx/essence_parser/IABEssenceParser.h>
#include <bmx/BitBuffer.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>
#include <bmx/Utils.h>

using namespace std;
using namespace bmx;

#define IAB_PREAMBLE_TAG 0x01
#define IAB_IAFRAME_TAG 0x02

// tag (1 byte) and length (4 bytes) in front of the Preamble and of the IAFrame
#define IAB_TAG_LENGTH_SIZE 5

#define IAB_VERSION 0x01

// The rates indexed by the FrameRate and SampleRate codes
static const Rational IAB_FRAME_RATES[] = {
    {24, 1}, {25, 1}, {30, 1}, {48, 1}, {50, 1}, {60, 1}, {96, 1}, {100, 1}, {120, 1}, {24000, 1001},
};
static const Rational IAB_SAMPLE_RATES[] = {
    {48000, 1},
    {96000, 1},
};
static const uint32_t IAB_BIT_DEPTHS[] = {16, 24};

static uint32_t get_uint32_be(const unsigned char *data)
{
    return ((uint32_t)data[0] << 24) | ((uint32_t)data[1] << 16) | ((uint32_t)data[2] << 8) | (uint32_t)data[3];
}

uint32_t bmx::read_iab_bits(GetBitBuffer *buffer, uint8_t num_bits)
{
    uint32_t value = 0;
    if (!buffer->GetBits(num_bits, &value))
        BMX_EXCEPTION(("IAB frame ends inside a %u-bit field", num_bits));

    return value;
}

uint32_t bmx::read_iab_plex(GetBitBuffer *buffer, uint8_t num_bits)
{
    uint8_t field_size = num_bits;
    while (true) {
        uint32_t value = read_iab_bits(buffer, field_size);
        if (field_size >= 32 || value != ((uint32_t)1 << field_size) - 1)
            return value;
        field_size = (uint8_t)(field_size * 2);
    }
}

IABEssenceParser::IABEssenceParser() : EssenceParser()
{
    ResetFrameInfo();
}

IABEssenceParser::~IABEssenceParser() {}

uint32_t IABEssenceParser::ParseFrameStart(const unsigned char *data, uint32_t data_size)
{
    BMX_CHECK(data_size != ESSENCE_PARSER_NULL_OFFSET);
    (void)data;

    // The bitstream has no sync pattern to search for: a frame is expected at the start of the data and
    // ParseFrameSize rejects data that does not start with one
    return 0;
}

void IABEssenceParser::ResetParseFrameSize()
{
    // ParseFrameSize keeps no state between calls
}

uint32_t IABEssenceParser::ParseFrameSize(const unsigned char *data, uint32_t data_size)
{
    BMX_CHECK(data_size != ESSENCE_PARSER_NULL_OFFSET);

    if (data_size < IAB_TAG_LENGTH_SIZE)
        return ESSENCE_PARSER_NULL_OFFSET;
    if (data[0] != IAB_PREAMBLE_TAG)
        BMX_EXCEPTION(("IAB frame starts with tag 0x%02x, not the Preamble tag 0x01", data[0]));

    uint32_t preamble_length = get_uint32_be(&data[1]);
    uint64_t iaframe_offset = (uint64_t)IAB_TAG_LENGTH_SIZE + preamble_length;
    // a frame size must fit in 32 bits and differ from ESSENCE_PARSER_NULL_OFFSET
    if (iaframe_offset + IAB_TAG_LENGTH_SIZE >= ESSENCE_PARSER_NULL_OFFSET)
        BMX_EXCEPTION(("IAB PreambleLength %u is too large", preamble_length));
    if (iaframe_offset + IAB_TAG_LENGTH_SIZE > data_size)
        return ESSENCE_PARSER_NULL_OFFSET;
    if (data[iaframe_offset] != IAB_IAFRAME_TAG) {
        BMX_EXCEPTION(("IAB Preamble is followed by tag 0x%02x, not the IAFrame tag 0x02", data[iaframe_offset]));
    }

    uint32_t iaframe_length = get_uint32_be(&data[iaframe_offset + 1]);
    uint64_t frame_size = iaframe_offset + IAB_TAG_LENGTH_SIZE + iaframe_length;
    if (iaframe_length == 0 || frame_size >= ESSENCE_PARSER_NULL_OFFSET)
        BMX_EXCEPTION(("IAB IAFrameLength %u is not valid", iaframe_length));
    if (frame_size > data_size)
        return ESSENCE_PARSER_NULL_OFFSET;

    return (uint32_t)frame_size;
}

void IABEssenceParser::ParseFrameInfo(const unsigned char *data, uint32_t data_size)
{
    ResetFrameInfo();

    uint32_t frame_size = ParseFrameSize(data, data_size);
    if (frame_size == ESSENCE_PARSER_NULL_OFFSET)
        BMX_EXCEPTION(("IAB frame is incomplete: %u bytes available", data_size));

    uint32_t iaframe_value_offset = IAB_TAG_LENGTH_SIZE + get_uint32_be(&data[1]) + IAB_TAG_LENGTH_SIZE;
    GetBitBuffer buffer(&data[iaframe_value_offset], frame_size - iaframe_value_offset);

    uint32_t element_id = read_iab_plex(&buffer, 8);
    if (element_id != IAB_ELEMENT_IA_FRAME)
        BMX_EXCEPTION(("IAB frame starts with ElementID 0x%x, not the IAFrame ElementID 0x08", element_id));
    uint32_t element_size = read_iab_plex(&buffer, 8);
    uint32_t rem_size = (uint32_t)(buffer.GetRemBitSize() / 8);
    if (element_size != rem_size)
        BMX_EXCEPTION(("IAFrame ElementSize is %u but %u bytes follow", element_size, rem_size));

    uint32_t version = read_iab_bits(&buffer, 8);
    if (version != IAB_VERSION)
        BMX_EXCEPTION(("IAFrame Version is %u, not %u", version, IAB_VERSION));
    uint32_t sample_rate = read_iab_bits(&buffer, 2);
    if (sample_rate >= BMX_ARRAY_SIZE(IAB_SAMPLE_RATES))
        BMX_EXCEPTION(("IAFrame SampleRate code %u is reserved", sample_rate));
    uint32_t bit_depth = read_iab_bits(&buffer, 2);
    if (bit_depth >= BMX_ARRAY_SIZE(IAB_BIT_DEPTHS))
        BMX_EXCEPTION(("IAFrame BitDepth code %u is reserved", bit_depth));
    uint32_t frame_rate = read_iab_bits(&buffer, 4);
    if (frame_rate >= BMX_ARRAY_SIZE(IAB_FRAME_RATES))
        BMX_EXCEPTION(("IAFrame FrameRate code %u is reserved", frame_rate));

    read_iab_plex(&buffer, 8); // MaxRendered
    uint32_t sub_element_count = read_iab_plex(&buffer, 8);

    uint32_t channel_count = 0;
    bool have_bed = false;
    vector<IABSubElement> sub_elements;
    uint32_t i;
    for (i = 0; i < sub_element_count; i++) {
        uint32_t sub_element_id = read_iab_plex(&buffer, 8);
        uint32_t sub_element_size = read_iab_plex(&buffer, 8);
        if (sub_element_size > buffer.GetRemBitSize() / 8) {
            BMX_EXCEPTION(("IAFrame sub-element %u with ElementID 0x%x and ElementSize %u runs past the IAFrame", i,
                           sub_element_id, sub_element_size));
        }

        if (sub_element_id == IAB_ELEMENT_BED_DEFINITION && !have_bed) {
            GetBitBuffer bed_buffer(buffer.GetData() + buffer.GetPos(), sub_element_size);
            read_iab_plex(&bed_buffer, 8);     // MetaID
            if (read_iab_bits(&bed_buffer, 1)) // ConditionalBed
                read_iab_bits(&bed_buffer, 8); // BedUseCase
            channel_count = read_iab_plex(&bed_buffer, 4);
            have_bed = true;
        }

        IABSubElement sub_element;
        sub_element.element_id = sub_element_id;
        sub_element.offset = iaframe_value_offset + buffer.GetPos();
        sub_element.size = sub_element_size;
        sub_elements.push_back(sub_element);

        buffer.SetBitPos(buffer.GetBitPos() + (uint64_t)sub_element_size * 8);
    }

    mSampleRate = IAB_SAMPLE_RATES[sample_rate];
    mBitDepth = IAB_BIT_DEPTHS[bit_depth];
    mFrameRate = IAB_FRAME_RATES[frame_rate];
    mChannelCount = channel_count;
    mSubElements.swap(sub_elements);
    mTrailingSize = (uint32_t)(buffer.GetRemBitSize() / 8);
}

Rational IABEssenceParser::GetFrameRate() const
{
    BMX_CHECK(HaveFrameRate());
    return mFrameRate;
}

Rational IABEssenceParser::GetSampleRate() const
{
    BMX_CHECK(HaveFrameRate());
    return mSampleRate;
}

uint32_t IABEssenceParser::GetBitDepth() const
{
    BMX_CHECK(HaveFrameRate());
    return mBitDepth;
}

void IABEssenceParser::ResetFrameInfo()
{
    mFrameRate = g_Null_Rational;
    mSampleRate = g_Null_Rational;
    mBitDepth = 0;
    mChannelCount = 0;
    mSubElements.clear();
    mTrailingSize = 0;
}
