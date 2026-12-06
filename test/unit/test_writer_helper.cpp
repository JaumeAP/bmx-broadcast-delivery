/*
 * Copyright (C) 2026, bmx-broadcast-delivery contributors
 * All Rights Reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 *     * Redistributions of source code must retain the above copyright notice,
 *       this list of conditions and the following disclaimer.
 *     * Redistributions in binary form must reproduce the above copyright
 *       notice, this list of conditions and the following disclaimer in the
 *       documentation and/or other materials provided with the distribution.
 *     * Neither the name of the copyright holder nor the names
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

// Unit tests of the writer helpers, the AS-10 MPEG-2 validator and the clip writer

#include <libMXF++/MXF.h>

#include <bmx/BMXException.h>
#include <bmx/Utils.h>
#include <bmx/as10/AS10MPEG2Validator.h>
#include <bmx/clip_writer/ClipWriter.h>
#include <bmx/wave/WaveFileIO.h>
#include <bmx/writer_helper/MPEG2LGWriterHelper.h>

#include "unit_test.h"

using namespace std;
using namespace bmx;
using namespace unit_test;


static vector<unsigned char> create_mpeg2_frame(bool gop_header, uint32_t temporal_reference, int picture_type)
{
    vector<unsigned char> data;
    if (gop_header) {
        // group_of_pictures_header: time code (25 bits), closed_gop = 0, broken_link = 0
        append_u32_be(&data, 0x000001b8);
        append_u32_be(&data, 0x00000000);
    }
    append_u32_be(&data, 0x00000100);
    data.push_back((unsigned char)(temporal_reference >> 2));
    data.push_back((unsigned char)(((temporal_reference & 0x03) << 6) | ((uint32_t)picture_type << 3)));
    data.push_back(0xff);
    data.push_back(0xf8);
    append_u32_be(&data, 0x00000000);
    return data;
}

static void test_mpeg2lg_writer_helper()
{
    // A key frame with a temporal reference >= 128 in an open GOP. The temporal reference was stored
    // in an int8_t, which turned 130 into -126
    const int I_TYPE = 1, P_TYPE = 2, B_TYPE = 3;
    MPEG2LGWriterHelper helper;
    vector<unsigned char> frame;

    frame = create_mpeg2_frame(true, 0, I_TYPE);
    CHECK_NO_THROW(helper.ProcessFrame(&frame[0], (uint32_t)frame.size()));
    frame = create_mpeg2_frame(true, 0, P_TYPE);
    CHECK_NO_THROW(helper.ProcessFrame(&frame[0], (uint32_t)frame.size()));
    frame = create_mpeg2_frame(false, 1, P_TYPE);
    CHECK_NO_THROW(helper.ProcessFrame(&frame[0], (uint32_t)frame.size()));
    frame = create_mpeg2_frame(false, 130, I_TYPE);
    CHECK_NO_THROW(helper.ProcessFrame(&frame[0], (uint32_t)frame.size()));
    CHECK_EQ(helper.GetTemporalReference(), 130);
    frame = create_mpeg2_frame(false, 2, B_TYPE);
    CHECK_NO_THROW(helper.ProcessFrame(&frame[0], (uint32_t)frame.size()));
    // the B-frame is displayed before the key frame at position 3, so it refers to the previous key
    // frame at position 0
    CHECK_EQ(helper.GetKeyFrameOffset(), -4);
}

static void test_as10_validator()
{
    string filename = work_path("as10_defaults_negative.txt");
    write_text_file(filename, "shimname: HIGH_HD_2014\nmaxgop: -1\n");
    AS10MPEG2Validator *validator = 0;
    CHECK_THROWS(validator = new AS10MPEG2Validator(AS10_HIGH_HD_2014, filename.c_str(), 0, false, false));
    delete validator;
    validator = 0;

    filename = work_path("as10_defaults_valid.txt");
    write_text_file(filename, "shimname: HIGH_HD_2014\nmaxgop: 0\nMaxBFrames: 2\n");
    CHECK_NO_THROW(validator = new AS10MPEG2Validator(AS10_HIGH_HD_2014, filename.c_str(), 0, false, false));
    delete validator;
}

static void test_clip_writer_wave()
{
    ClipWriter *clip = ClipWriter::OpenNewWaveClip(WaveFileIO::OpenNew(work_path("clip_writer_wave.wav")));
    ClipWriterTrack *track = clip->CreateTrack(WAVE_PCM);
    CHECK_THROWS(track->SetQuantizationBits(UINT16_MAX + 1));
    CHECK_NO_THROW(track->SetQuantizationBits(24));
    CHECK_THROWS(track->SetChannelCount(UINT16_MAX + 1));
    CHECK_NO_THROW(track->SetChannelCount(UINT16_MAX));
    CHECK_NO_THROW(track->SetChannelCount(2));
    delete clip;
}


void unit_test::get_writer_helper_tests(vector<TestCase> *tests)
{
    const TestCase cases[] = {
        UNIT_TEST_CASE(test_mpeg2lg_writer_helper),
        UNIT_TEST_CASE(test_as10_validator),
        UNIT_TEST_CASE(test_clip_writer_wave),
    };
    tests->insert(tests->end(), cases, cases + BMX_ARRAY_SIZE(cases));
}
