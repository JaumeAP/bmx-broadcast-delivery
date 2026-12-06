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

// Unit tests of the essence parsers and their bit buffers

#include <libMXF++/MXF.h>

#include <bmx/BMXException.h>
#include <bmx/Utils.h>
#include <bmx/essence_parser/AVCEssenceParser.h>
#include <bmx/essence_parser/J2CEssenceParser.h>
#include <bmx/essence_parser/JXSEssenceParser.h>
#include <bmx/essence_parser/VC2EssenceParser.h>

#include "unit_test.h"

using namespace std;
using namespace bmx;
using namespace unit_test;


static void test_avc_bit_buffer()
{
    // GetII with 0 and 64 bits: a shift by 64 was undefined
    unsigned char data[16] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xfe, 0x80, 0, 0, 0, 0, 0, 0, 0};
    {
        AVCGetBitBuffer buffer(data, sizeof(data));
        int64_t value = 1;
        buffer.GetII(0, &value);
        CHECK_EQ(value, 0);
        buffer.GetII(64, &value);
        CHECK_EQ(value, -2);
        buffer.GetII(1, &value);
        CHECK_EQ(value, -1);
        buffer.GetII(7, &value);
        CHECK_EQ(value, 0);
    }

    // signed Exp-Golomb: codeNum 0, 1, 2, 3, 4 -> 0, 1, -1, 2, -2
    // bits: 1 010 011 00100 00101 -> 1010 0110 0100 0010 1000 0000
    unsigned char se_data[8] = {0xa6, 0x42, 0x80, 0x00, 0x00, 0x00, 0x00, 0x00};
    {
        AVCGetBitBuffer buffer(se_data, sizeof(se_data));
        int64_t i64 = 99;
        buffer.GetSE(&i64);
        CHECK_EQ(i64, 0);
        buffer.GetSE(&i64);
        CHECK_EQ(i64, 1);
        int32_t i32 = 99;
        buffer.GetSE(&i32);
        CHECK_EQ(i32, -1);
        buffer.GetSE(&i32);
        CHECK_EQ(i32, 2);
        buffer.GetSE(&i64);
        CHECK_EQ(i64, -2);
    }
}

// Writes H.264 NAL units bit by bit, with start codes and emulation prevention bytes
class AVCNALWriter
{
public:
    void Start(unsigned char nal_unit_byte)
    {
        mBits.clear();
        PutBits(8, nal_unit_byte);
    }

    void PutBits(int num_bits, uint64_t value)
    {
        int i;
        for (i = num_bits - 1; i >= 0; i--)
            mBits.push_back((unsigned char)((value >> i) & 1));
    }

    void PutUE(uint64_t value)
    {
        uint64_t code = value + 1;
        int num_bits = 0;
        while ((code >> num_bits) > 1)
            num_bits++;
        PutBits(num_bits, 0);
        PutBits(num_bits + 1, code);
    }

    void PutSE(int64_t value)
    {
        if (value > 0)
            PutUE((uint64_t)(2 * value - 1));
        else
            PutUE((uint64_t)(-2 * value));
    }

    // Completes the NAL unit with the RBSP trailing bits and appends it to the stream
    void End(vector<unsigned char> *stream)
    {
        mBits.push_back(1);
        while (mBits.size() % 8)
            mBits.push_back(0);

        stream->push_back(0);
        stream->push_back(0);
        stream->push_back(0);
        stream->push_back(1);
        int zero_count = 0;
        size_t i;
        for (i = 0; i < mBits.size(); i += 8) {
            unsigned char byte = 0;
            int j;
            for (j = 0; j < 8; j++)
                byte = (unsigned char)((byte << 1) | mBits[i + (size_t)j]);
            if (i > 0 && zero_count >= 2 && byte <= 3) {
                stream->push_back(3);
                zero_count = 0;
            }
            stream->push_back(byte);
            if (byte == 0)
                zero_count++;
            else
                zero_count = 0;
        }
    }

private:
    vector<unsigned char> mBits;
};

// Appends a baseline profile SPS with a VUI sample aspect ratio, a PPS and an IDR I slice
static void write_avc_sps_pps_idr(vector<unsigned char> *stream, uint32_t width_mbs, uint32_t height_mbs,
                                  uint16_t sar_width, uint16_t sar_height, uint8_t poc_type)
{
    AVCNALWriter writer;

    writer.Start(0x67);
    writer.PutBits(8, 66);              // profile_idc
    writer.PutBits(8, 0);               // constraint flags
    writer.PutBits(8, 40);              // level_idc
    writer.PutUE(0);                    // seq_parameter_set_id
    writer.PutUE(0);                    // log2_max_frame_num_minus4
    writer.PutUE(poc_type);             // pic_order_cnt_type
    if (poc_type == 0) {
        writer.PutUE(0);                // log2_max_pic_order_cnt_lsb_minus4
    } else if (poc_type == 1) {
        writer.PutBits(1, 0);           // delta_pic_order_always_zero_flag
        writer.PutSE(0);                // offset_for_non_ref_pic
        writer.PutSE(0);                // offset_for_top_to_bottom_field
        writer.PutUE(1);                // num_ref_frames_in_pic_order_cnt_cycle
        writer.PutSE(2);                // offset_for_ref_frame[0]
    }
    writer.PutUE(1);                    // max_num_ref_frames
    writer.PutBits(1, 0);               // gaps_in_frame_num_value_allowed_flag
    writer.PutUE(width_mbs - 1);        // pic_width_in_mbs_minus1
    writer.PutUE(height_mbs - 1);       // pic_height_in_map_units_minus1
    writer.PutBits(1, 1);               // frame_mbs_only_flag
    writer.PutBits(1, 1);               // direct_8x8_inference_flag
    writer.PutBits(1, 0);               // frame_cropping_flag
    writer.PutBits(1, 1);               // vui_parameters_present_flag
    writer.PutBits(1, 1);               // aspect_ratio_info_present_flag
    writer.PutBits(8, 255);             // aspect_ratio_idc: Extended_SAR
    writer.PutBits(16, sar_width);
    writer.PutBits(16, sar_height);
    writer.PutBits(1, 0);               // overscan_info_present_flag
    writer.PutBits(1, 0);               // video_signal_type_present_flag
    writer.PutBits(1, 0);               // chroma_loc_info_present_flag
    writer.PutBits(1, 0);               // timing_info_present_flag
    writer.PutBits(1, 0);               // nal_hrd_parameters_present_flag
    writer.PutBits(1, 0);               // vcl_hrd_parameters_present_flag
    writer.PutBits(1, 0);               // pic_struct_present_flag
    writer.PutBits(1, 0);               // bitstream_restriction_flag
    writer.End(stream);

    writer.Start(0x68);
    writer.PutUE(0);                    // pic_parameter_set_id
    writer.PutUE(0);                    // seq_parameter_set_id
    writer.PutBits(1, 0);               // entropy_coding_mode_flag
    writer.PutBits(1, 0);               // bottom_field_pic_order_in_frame_present_flag
    writer.PutUE(0);                    // num_slice_groups_minus1
    writer.PutUE(0);                    // num_ref_idx_l0_default_active_minus1
    writer.PutUE(0);                    // num_ref_idx_l1_default_active_minus1
    writer.PutBits(1, 0);               // weighted_pred_flag
    writer.PutBits(2, 0);               // weighted_bipred_idc
    writer.PutSE(0);                    // pic_init_qp_minus26
    writer.PutSE(0);                    // pic_init_qs_minus26
    writer.PutSE(0);                    // chroma_qp_index_offset
    writer.PutBits(1, 0);               // deblocking_filter_control_present_flag
    writer.PutBits(1, 0);               // constrained_intra_pred_flag
    writer.PutBits(1, 0);               // redundant_pic_cnt_present_flag
    writer.End(stream);

    writer.Start(0x65);
    writer.PutUE(0);                    // first_mb_in_slice
    writer.PutUE(7);                    // slice_type: I
    writer.PutUE(0);                    // pic_parameter_set_id
    writer.PutBits(4, 0);               // frame_num
    writer.PutUE(0);                    // idr_pic_id
    if (poc_type == 0)
        writer.PutBits(4, 0);           // pic_order_cnt_lsb
    else if (poc_type == 1)
        writer.PutSE(0);                // delta_pic_order_cnt[0]
    writer.PutBits(1, 0);               // no_output_of_prior_pics_flag
    writer.PutBits(1, 0);               // long_term_reference_flag
    writer.PutSE(0);                    // slice_qp_delta
    writer.End(stream);
}

// Appends a non-IDR reference P slice
static void write_avc_p_slice(vector<unsigned char> *stream, uint8_t frame_num, uint8_t poc_type)
{
    AVCNALWriter writer;
    writer.Start(0x61);
    writer.PutUE(0);                    // first_mb_in_slice
    writer.PutUE(5);                    // slice_type: P
    writer.PutUE(0);                    // pic_parameter_set_id
    writer.PutBits(4, frame_num);       // frame_num
    if (poc_type == 0)
        writer.PutBits(4, (uint64_t)frame_num * 2);
    else if (poc_type == 1)
        writer.PutSE(0);                // delta_pic_order_cnt[0]
    writer.PutBits(1, 0);               // num_ref_idx_active_override_flag
    writer.PutBits(1, 0);               // ref_pic_list_modification_flag_l0
    writer.PutBits(1, 0);               // adaptive_ref_pic_marking_mode_flag
    writer.PutSE(0);                    // slice_qp_delta
    writer.End(stream);
}

static void test_avc_sps_sample_aspect_ratio()
{
    // the extended sample aspect ratio and the display size of large pictures are read from the SPS
    uint32_t width_mbs[3] = {120, 45, 32769};
    uint32_t height_mbs[3] = {68, 36, 1};
    uint16_t sar_width[3] = {1, 16, 65535};
    uint16_t sar_height[3] = {1, 11, 1};
    int i;
    for (i = 0; i < 3; i++) {
        vector<unsigned char> stream;
        write_avc_sps_pps_idr(&stream, width_mbs[i], height_mbs[i], sar_width[i], sar_height[i], 2);

        AVCEssenceParser parser;
        CHECK_NO_THROW(parser.ParseFrameInfo2(&stream[0], ParsedFrameSize((uint32_t)stream.size())));
        CHECK_EQ(parser.GetSampleAspectRatio().numerator, sar_width[i]);
        CHECK_EQ(parser.GetSampleAspectRatio().denominator, sar_height[i]);
        CHECK_EQ(parser.GetDisplayWidth(), width_mbs[i] * 16);
        CHECK_EQ(parser.GetDisplayHeight(), height_mbs[i] * 16);
    }
}

static void test_avc_poc_type_1()
{
    // pic_order_cnt_type 1 with a non-IDR reference frame after the IDR frame
    vector<unsigned char> stream;
    write_avc_sps_pps_idr(&stream, 2, 2, 1, 1, 1);
    uint32_t idr_size = (uint32_t)stream.size();
    write_avc_p_slice(&stream, 1, 1);
    uint32_t p_size = (uint32_t)stream.size() - idr_size;

    AVCEssenceParser parser;
    POCState poc_state;
    int32_t pic_order_cnt = -1;
    CHECK_NO_THROW(parser.ParseFrameInfo2(&stream[0], ParsedFrameSize(idr_size)));
    CHECK_NO_THROW(parser.DecodePOC(&poc_state, &pic_order_cnt));
    CHECK_EQ(pic_order_cnt, 0);
    CHECK_NO_THROW(parser.ParseFrameInfo2(&stream[idr_size], ParsedFrameSize(p_size)));
    CHECK_NO_THROW(parser.DecodePOC(&poc_state, &pic_order_cnt));
    // expectedDeltaPerPicOrderCntCycle is 2: the 1st frame after the IDR frame has POC 2
    CHECK_EQ(pic_order_cnt, 2);
}

static void test_vc2_bit_buffer()
{
    unsigned char data[16];
    size_t i;
    for (i = 0; i < sizeof(data); i++)
        data[i] = (unsigned char)(i + 1);

    VC2GetBitBuffer buffer(data, sizeof(data));
    uint64_t value = 0;
    CHECK_NO_THROW(value = buffer.GetUIntLit(4));
    CHECK_EQ(value, 0x01020304);
    CHECK_NO_THROW(value = buffer.GetUIntLit(8));
    CHECK_EQ(value, UINT64_C(0x05060708090a0b0c));
    CHECK_THROWS(buffer.GetUIntLit(9));
    CHECK_THROWS(buffer.GetUIntLit(32)); // 32 * 8 wrapped to 0 bits in a uint8_t
}

static vector<unsigned char> create_j2c_codestream(uint32_t xsiz, uint32_t ysiz, uint32_t xosiz, uint32_t yosiz,
                                                   uint32_t xtsiz, uint32_t ytsiz, uint32_t xtosiz, uint32_t ytosiz)
{
    vector<unsigned char> data;
    append_u16_be(&data, 0xff4f); // SOC
    append_u16_be(&data, 0xff51); // SIZ
    append_u16_be(&data, 38 + 3 * 3);
    append_u16_be(&data, 0);      // Rsiz
    append_u32_be(&data, xsiz);
    append_u32_be(&data, ysiz);
    append_u32_be(&data, xosiz);
    append_u32_be(&data, yosiz);
    append_u32_be(&data, xtsiz);
    append_u32_be(&data, ytsiz);
    append_u32_be(&data, xtosiz);
    append_u32_be(&data, ytosiz);
    append_u16_be(&data, 3);      // Csiz
    int c;
    for (c = 0; c < 3; c++) {
        data.push_back(7);        // Ssiz: 8-bit unsigned
        data.push_back(1);        // XRsiz
        data.push_back(1);        // YRsiz
    }
    append_u16_be(&data, 0xffd9); // EOC
    return data;
}

static void test_j2c_parser()
{
    struct
    {
        uint32_t xsiz, ysiz, xosiz, yosiz, xtsiz, ytsiz, xtosiz, ytosiz;
        bool valid;
    } siz_tests[] = {
        {1920, 1080,   0,  0, 1920, 1080,   0,  0, true},
        {1920, 1080,  10, 20,  100,  100,  10, 20, true},   // tile origin at the image origin
        {1920, 1080,  10, 20,  100,  100,   0,  0, true},   // tile covers the image origin
        {1920, 1080,  10,  0,  100,  100,  11,  0, false},  // XTOsiz > XOsiz
        {1920, 1080,   0, 10,  100,  100,   0, 11, false},  // YTOsiz > YOsiz
        {1920, 1080, 1920, 0,  100,  100,   0,  0, false},  // XOsiz >= Xsiz
        {1920, 1080,   0, 1080, 100, 100,   0,  0, false},  // YOsiz >= Ysiz
        {1920, 1080,   0,  0,    0,  100,   0,  0, false},  // XTsiz == 0
        {1920, 1080,   0,  0,  100,    0,   0,  0, false},  // YTsiz == 0
        {1920, 1080,  20,  0,   10,  100,  10,  0, false},  // first tile does not cover the image origin
        {1920, 1080,   0, 20,  100,   10,   0, 10, false},
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(siz_tests); i++) {
        vector<unsigned char> data = create_j2c_codestream(siz_tests[i].xsiz, siz_tests[i].ysiz,
                                                           siz_tests[i].xosiz, siz_tests[i].yosiz,
                                                           siz_tests[i].xtsiz, siz_tests[i].ytsiz,
                                                           siz_tests[i].xtosiz, siz_tests[i].ytosiz);
        J2CEssenceParser parser;
        if (siz_tests[i].valid) {
            CHECK_NO_THROW(parser.ParseFrameInfo(&data[0], (uint32_t)data.size()));
        } else {
            CHECK_THROWS(parser.ParseFrameInfo(&data[0], (uint32_t)data.size()));
            CHECK_EQ(parser.ParseFrameSize(&data[0], (uint32_t)data.size()), ESSENCE_PARSER_NULL_FRAME_SIZE);
        }
    }
}

static void test_jxs_component_table()
{
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(JXS_TEST_FILES); i++) {
        vector<unsigned char> data = read_binary_file(data_path(JXS_TEST_FILES[i].name));

        JXSEssenceParser parser;
        CHECK_NO_THROW(parser.ParseFrameInfo(&data[0], (uint32_t)data.size()));
        CHECK_EQ(parser.GetJPEGXSNc(), 3);

        // a component table with fewer entries than components (Nc = 3) is rejected
        size_t cdt_offset = find_jxs_marker(data, JXS_CDT_MARKER);
        CHECK(cdt_offset != JXS_NO_MARKER);
        if (cdt_offset == JXS_NO_MARKER)
            continue;
        vector<unsigned char> short_cdt = data;
        short_cdt[cdt_offset + 2] = 0;
        short_cdt[cdt_offset + 3] = 6; // Lcdt: 2 components
        JXSEssenceParser short_parser;
        CHECK_THROWS(short_parser.ParseFrameInfo(&short_cdt[0], (uint32_t)short_cdt.size()));
    }
}


void unit_test::get_essence_parser_tests(vector<TestCase> *tests)
{
    const TestCase cases[] = {
        UNIT_TEST_CASE(test_avc_bit_buffer),
        UNIT_TEST_CASE(test_avc_sps_sample_aspect_ratio),
        UNIT_TEST_CASE(test_avc_poc_type_1),
        UNIT_TEST_CASE(test_vc2_bit_buffer),
        UNIT_TEST_CASE(test_j2c_parser),
        UNIT_TEST_CASE(test_jxs_component_table),
    };
    tests->insert(tests->end(), cases, cases + BMX_ARRAY_SIZE(cases));
}
