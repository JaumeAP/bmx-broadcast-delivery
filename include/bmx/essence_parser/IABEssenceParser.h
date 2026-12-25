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

#ifndef BMX_IAB_ESSENCE_PARSER_H_
#define BMX_IAB_ESSENCE_PARSER_H_

#include <vector>

#include <bmx/BitBuffer.h>
#include <bmx/essence_parser/EssenceParser.h>

namespace bmx
{

// ElementID values (SMPTE ST 2098-2 Table 14)
#define IAB_ELEMENT_IA_FRAME 0x08
#define IAB_ELEMENT_BED_DEFINITION 0x10
#define IAB_ELEMENT_BED_REMAP 0x20
#define IAB_ELEMENT_OBJECT_DEFINITION 0x40
#define IAB_ELEMENT_AUDIO_DATA_DLC 0x200

// Read a field of num_bits, or a Plex(num_bits) field: a value with all bits set escapes to a field of twice the size,
// up to 32 bits. Both throw a BMXException when the buffer ends inside the field.
uint32_t read_iab_bits(GetBitBuffer *buffer, uint8_t num_bits);
uint32_t read_iab_plex(GetBitBuffer *buffer, uint8_t num_bits);

// A direct sub-element of the IAFrame: the offset of its payload from the start of the frame data, and its size
struct IABSubElement
{
    uint32_t element_id;
    uint32_t offset;
    uint32_t size;
};

// Parser of an IABitstream (SMPTE ST 2098-2): a sequence of frames, each a Preamble (tag 0x01) followed by an
// IAFrame (tag 0x02), both with a 32-bit length.
class IABEssenceParser : public EssenceParser
{
public:
    IABEssenceParser();
    virtual ~IABEssenceParser();

    virtual uint32_t ParseFrameStart(const unsigned char *data, uint32_t data_size);

    virtual void ResetParseFrameSize();
    // Returns the size of the Preamble and IAFrame pair at the start of data, or ESSENCE_PARSER_NULL_OFFSET when
    // more data is needed. Throws a BMXException when data does not start with such a pair, instead of returning
    // ESSENCE_PARSER_NULL_FRAME_SIZE: the raw essence reader ends the input at an invalid frame without an error,
    // which would truncate the output silently.
    virtual uint32_t ParseFrameSize(const unsigned char *data, uint32_t data_size);

    // Reads the IAFrame header and the first BedDefinition of the frame at the start of data. Throws a
    // BMXException when the data is not a complete, well-formed frame; the frame information is then reset
    // (HaveFrameRate() false, channel count 0).
    virtual void ParseFrameInfo(const unsigned char *data, uint32_t data_size);

public:
    bool HaveFrameRate() const { return mFrameRate.numerator != 0; }

    Rational GetFrameRate() const;
    Rational GetSampleRate() const;
    uint32_t GetBitDepth() const;
    // ChannelCount of the first BedDefinition sub-element of the IAFrame; 0 when the frame has none
    uint32_t GetChannelCount() const { return mChannelCount; }
    const std::vector<IABSubElement> &GetSubElements() const { return mSubElements; }
    // Bytes of the IAFrame after its last sub-element; ST 2098-2 has none
    uint32_t GetTrailingSize() const { return mTrailingSize; }

private:
    void ResetFrameInfo();

private:
    // decoded from the FrameRate, SampleRate and BitDepth codes; null or 0 when no frame was parsed
    Rational mFrameRate;
    Rational mSampleRate;
    uint32_t mBitDepth;
    uint32_t mChannelCount;
    std::vector<IABSubElement> mSubElements;
    uint32_t mTrailingSize;
};

}; // namespace bmx

#endif
