/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

// Unit tests of the essence parsers and their bit buffers

#include <libMXF++/MXF.h>

#include <bmx/BMXException.h>
#include <bmx/Utils.h>
#include <bmx/essence_parser/AVCEssenceParser.h>
#include <bmx/essence_parser/IABEssenceParser.h>
#include <bmx/essence_parser/IMFIABConstraints.h>
#include <bmx/essence_parser/J2CEssenceParser.h>
#include <bmx/essence_parser/JXSEssenceParser.h>
#include <bmx/essence_parser/MPEG2EssenceParser.h>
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
                                  uint16_t sar_width, uint16_t sar_height, uint8_t poc_type,
                                  uint32_t num_units_in_tick = 0, uint32_t time_scale = 0,
                                  uint32_t log2_max_poc_lsb_minus4 = 0)
{
    AVCNALWriter writer;

    writer.Start(0x67);
    writer.PutBits(8, 66);  // profile_idc
    writer.PutBits(8, 0);   // constraint flags
    writer.PutBits(8, 40);  // level_idc
    writer.PutUE(0);        // seq_parameter_set_id
    writer.PutUE(0);        // log2_max_frame_num_minus4
    writer.PutUE(poc_type); // pic_order_cnt_type
    if (poc_type == 0) {
        writer.PutUE(log2_max_poc_lsb_minus4); // log2_max_pic_order_cnt_lsb_minus4
    } else if (poc_type == 1) {
        writer.PutBits(1, 0); // delta_pic_order_always_zero_flag
        writer.PutSE(0);      // offset_for_non_ref_pic
        writer.PutSE(0);      // offset_for_top_to_bottom_field
        writer.PutUE(1);      // num_ref_frames_in_pic_order_cnt_cycle
        writer.PutSE(2);      // offset_for_ref_frame[0]
    }
    writer.PutUE(1);              // max_num_ref_frames
    writer.PutBits(1, 0);         // gaps_in_frame_num_value_allowed_flag
    writer.PutUE(width_mbs - 1);  // pic_width_in_mbs_minus1
    writer.PutUE(height_mbs - 1); // pic_height_in_map_units_minus1
    writer.PutBits(1, 1);         // frame_mbs_only_flag
    writer.PutBits(1, 1);         // direct_8x8_inference_flag
    writer.PutBits(1, 0);         // frame_cropping_flag
    writer.PutBits(1, 1);         // vui_parameters_present_flag
    writer.PutBits(1, 1);         // aspect_ratio_info_present_flag
    writer.PutBits(8, 255);       // aspect_ratio_idc: Extended_SAR
    writer.PutBits(16, sar_width);
    writer.PutBits(16, sar_height);
    writer.PutBits(1, 0);              // overscan_info_present_flag
    writer.PutBits(1, 0);              // video_signal_type_present_flag
    writer.PutBits(1, 0);              // chroma_loc_info_present_flag
    writer.PutBits(1, time_scale > 0); // timing_info_present_flag
    if (time_scale > 0) {
        writer.PutBits(32, num_units_in_tick);
        writer.PutBits(32, time_scale);
        writer.PutBits(1, 1); // fixed_frame_rate_flag
    }
    writer.PutBits(1, 0); // nal_hrd_parameters_present_flag
    writer.PutBits(1, 0); // vcl_hrd_parameters_present_flag
    writer.PutBits(1, 0); // pic_struct_present_flag
    writer.PutBits(1, 0); // bitstream_restriction_flag
    writer.End(stream);

    writer.Start(0x68);
    writer.PutUE(0);      // pic_parameter_set_id
    writer.PutUE(0);      // seq_parameter_set_id
    writer.PutBits(1, 0); // entropy_coding_mode_flag
    writer.PutBits(1, 0); // bottom_field_pic_order_in_frame_present_flag
    writer.PutUE(0);      // num_slice_groups_minus1
    writer.PutUE(0);      // num_ref_idx_l0_default_active_minus1
    writer.PutUE(0);      // num_ref_idx_l1_default_active_minus1
    writer.PutBits(1, 0); // weighted_pred_flag
    writer.PutBits(2, 0); // weighted_bipred_idc
    writer.PutSE(0);      // pic_init_qp_minus26
    writer.PutSE(0);      // pic_init_qs_minus26
    writer.PutSE(0);      // chroma_qp_index_offset
    writer.PutBits(1, 0); // deblocking_filter_control_present_flag
    writer.PutBits(1, 0); // constrained_intra_pred_flag
    writer.PutBits(1, 0); // redundant_pic_cnt_present_flag
    writer.End(stream);

    writer.Start(0x65);
    writer.PutUE(0);      // first_mb_in_slice
    writer.PutUE(7);      // slice_type: I
    writer.PutUE(0);      // pic_parameter_set_id
    writer.PutBits(4, 0); // frame_num
    writer.PutUE(0);      // idr_pic_id
    if (poc_type == 0)
        writer.PutBits(4, 0); // pic_order_cnt_lsb
    else if (poc_type == 1)
        writer.PutSE(0);  // delta_pic_order_cnt[0]
    writer.PutBits(1, 0); // no_output_of_prior_pics_flag
    writer.PutBits(1, 0); // long_term_reference_flag
    writer.PutSE(0);      // slice_qp_delta
    writer.End(stream);
}

// Appends a non-IDR reference P slice
static void write_avc_p_slice(vector<unsigned char> *stream, uint8_t frame_num, uint8_t poc_type)
{
    AVCNALWriter writer;
    writer.Start(0x61);
    writer.PutUE(0);              // first_mb_in_slice
    writer.PutUE(5);              // slice_type: P
    writer.PutUE(0);              // pic_parameter_set_id
    writer.PutBits(4, frame_num); // frame_num
    if (poc_type == 0)
        writer.PutBits(4, (uint64_t)frame_num * 2);
    else if (poc_type == 1)
        writer.PutSE(0);  // delta_pic_order_cnt[0]
    writer.PutBits(1, 0); // num_ref_idx_active_override_flag
    writer.PutBits(1, 0); // ref_pic_list_modification_flag_l0
    writer.PutBits(1, 0); // adaptive_ref_pic_marking_mode_flag
    writer.PutSE(0);      // slice_qp_delta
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

static void test_avc_sps_frame_rate()
{
    // num_units_in_tick, time_scale and the expected frame rate: time_scale / (2 * num_units_in_tick)
    const uint32_t values[][4] = {
        {1, 50, 25, 1},
        {1001, 60000, 30000, 1001},
        {0x80000000, 0xffffffff, 0, 1}, // 2^32 is not a zero denominator
        {1, 0x80000000, 0x40000000, 1}, // time_scale is not negative
        {2589662489U, 1552613376, 0, 1},
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(values); i++) {
        vector<unsigned char> stream;
        write_avc_sps_pps_idr(&stream, 120, 68, 1, 1, 2, values[i][0], values[i][1]);

        AVCEssenceParser parser;
        CHECK_NO_THROW(parser.ParseFrameInfo2(&stream[0], ParsedFrameSize((uint32_t)stream.size())));
        CHECK_EQ(parser.GetFrameRate().numerator, (int32_t)values[i][2]);
        CHECK_EQ(parser.GetFrameRate().denominator, (int32_t)values[i][3]);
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

static void test_avc_poc_type_0_range()
{
    // log2_max_pic_order_cnt_lsb_minus4 has a maximum of 12
    uint32_t values[2] = {12, 40};
    int i;
    for (i = 0; i < 2; i++) {
        vector<unsigned char> stream;
        write_avc_sps_pps_idr(&stream, 2, 2, 1, 1, 0, 0, 0, values[i]);
        stream.insert(stream.end(), 16, 0x55); // enough bits for the slice header

        AVCEssenceParser parser;
        POCState poc_state;
        int32_t pic_order_cnt = 0;
        CHECK_NO_THROW(parser.ParseFrameInfo2(&stream[0], ParsedFrameSize((uint32_t)stream.size())));
        if (i == 0)
            CHECK_NO_THROW(parser.DecodePOC(&poc_state, &pic_order_cnt));
        else
            CHECK_THROWS(parser.DecodePOC(&poc_state, &pic_order_cnt));
    }
}

static void test_mpeg2_frame_rate_extension()
{
    // frame_rate_code 4, 30000/1001, and sequence extensions with a frame rate extension of 1/32
    const unsigned char sequence_header[] = {0, 0, 1, 0xb3, 0x78, 0x04, 0x38, 0x34, 0xff, 0xff, 0xe0, 0x00};
    const unsigned char extension[] = {0, 0, 1, 0xb5, 0x14, 0x82, 0x00, 0x01, 0x00, 0x1f};
    int count;
    for (count = 1; count <= 8; count++) {
        vector<unsigned char> data(sequence_header, sequence_header + sizeof(sequence_header));
        int i;
        for (i = 0; i < count; i++)
            data.insert(data.end(), extension, extension + sizeof(extension));
        data.insert(data.end(), 8, 0xff);

        MPEG2EssenceParser parser;
        CHECK_NO_THROW(parser.ParseFrameInfo(&data[0], (uint32_t)data.size()));
        if (count == 1) {
            CHECK(parser.HaveKnownFrameRate());
            CHECK_EQ(parser.GetFrameRate().numerator, 30000);
            CHECK_EQ(parser.GetFrameRate().denominator, 1001 * 32);
        } else if (count > 4) { // 1001 * 32^5 does not fit in 32 bits
            CHECK(!parser.HaveKnownFrameRate());
            CHECK_EQ(parser.GetFrameRate().numerator, 0);
        }
    }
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
    append_u16_be(&data, 0); // Rsiz
    append_u32_be(&data, xsiz);
    append_u32_be(&data, ysiz);
    append_u32_be(&data, xosiz);
    append_u32_be(&data, yosiz);
    append_u32_be(&data, xtsiz);
    append_u32_be(&data, ytsiz);
    append_u32_be(&data, xtosiz);
    append_u32_be(&data, ytosiz);
    append_u16_be(&data, 3); // Csiz
    int c;
    for (c = 0; c < 3; c++) {
        data.push_back(7); // Ssiz: 8-bit unsigned
        data.push_back(1); // XRsiz
        data.push_back(1); // YRsiz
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
        {1920, 1080, 0, 0, 1920, 1080, 0, 0, true},
        {1920, 1080, 10, 20, 100, 100, 10, 20, true}, // tile origin at the image origin
        {1920, 1080, 10, 20, 100, 100, 0, 0, true},   // tile covers the image origin
        {1920, 1080, 10, 0, 100, 100, 11, 0, false},  // XTOsiz > XOsiz
        {1920, 1080, 0, 10, 100, 100, 0, 11, false},  // YTOsiz > YOsiz
        {1920, 1080, 1920, 0, 100, 100, 0, 0, false}, // XOsiz >= Xsiz
        {1920, 1080, 0, 1080, 100, 100, 0, 0, false}, // YOsiz >= Ysiz
        {1920, 1080, 0, 0, 0, 100, 0, 0, false},      // XTsiz == 0
        {1920, 1080, 0, 0, 100, 0, 0, 0, false},      // YTsiz == 0
        {1920, 1080, 20, 0, 10, 100, 10, 0, false},   // first tile does not cover the image origin
        {1920, 1080, 0, 20, 100, 10, 0, 10, false},
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(siz_tests); i++) {
        vector<unsigned char> data =
            create_j2c_codestream(siz_tests[i].xsiz, siz_tests[i].ysiz, siz_tests[i].xosiz, siz_tests[i].yosiz,
                                  siz_tests[i].xtsiz, siz_tests[i].ytsiz, siz_tests[i].xtosiz, siz_tests[i].ytosiz);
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

        // the size of a marker segment includes its own 2 bytes
        short_cdt[cdt_offset + 3] = 1;
        CHECK_THROWS(short_parser.ParseFrameInfo(&short_cdt[0], (uint32_t)short_cdt.size()));
    }
}

// SMPTE ST 2098-2 Plex(8): a value of 0xff or more escapes to 16 bits, and of 0xffff or more to 32 bits
static void append_iab_plex8(vector<unsigned char> *data, uint32_t value)
{
    if (value < 0xff) {
        data->push_back((unsigned char)value);
    } else if (value < 0xffff) {
        data->push_back(0xff);
        append_u16_be(data, (uint16_t)value);
    } else {
        data->push_back(0xff);
        append_u16_be(data, 0xffff);
        append_u32_be(data, value);
    }
}

static vector<unsigned char> iab_element(uint32_t element_id, const vector<unsigned char> &payload,
                                         int32_t size_delta = 0)
{
    vector<unsigned char> element;
    append_iab_plex8(&element, element_id);
    append_iab_plex8(&element, (uint32_t)((int32_t)payload.size() + size_delta));
    element.insert(element.end(), payload.begin(), payload.end());
    return element;
}

// BedDefinition up to ChannelCount: MetaID 1, then the given bytes holding ConditionalBed, BedUseCase and ChannelCount
static vector<unsigned char> iab_bed(const vector<unsigned char> &bits)
{
    vector<unsigned char> payload(1, 0x01);
    payload.insert(payload.end(), bits.begin(), bits.end());
    return iab_element(0x10, payload);
}

struct IABTestFrame
{
    uint8_t version = 1;
    uint8_t sample_rate_code = 0;
    uint8_t bit_depth_code = 1;
    uint8_t frame_rate_code = 0;
    vector<vector<unsigned char>> sub_elements;
    int32_t sub_element_count_delta = 0;
    uint32_t element_id = 0x08;
    int32_t element_size_delta = 0;
    uint8_t preamble_tag = 0x01;
    uint8_t iaframe_tag = 0x02;
    uint32_t preamble_size = 3;
};

static vector<unsigned char> iab_frame(const IABTestFrame &frame)
{
    vector<unsigned char> body;
    body.push_back(frame.version);
    body.push_back(
        (unsigned char)((frame.sample_rate_code << 6) | (frame.bit_depth_code << 4) | frame.frame_rate_code));
    append_iab_plex8(&body, 2); // MaxRendered
    append_iab_plex8(&body, (uint32_t)((int32_t)frame.sub_elements.size() + frame.sub_element_count_delta));
    size_t i;
    for (i = 0; i < frame.sub_elements.size(); i++)
        body.insert(body.end(), frame.sub_elements[i].begin(), frame.sub_elements[i].end());
    vector<unsigned char> iaframe = iab_element(frame.element_id, body, frame.element_size_delta);

    vector<unsigned char> data;
    data.push_back(frame.preamble_tag);
    append_u32_be(&data, frame.preamble_size);
    data.insert(data.end(), frame.preamble_size, 0xaa);
    data.push_back(frame.iaframe_tag);
    append_u32_be(&data, (uint32_t)iaframe.size());
    data.insert(data.end(), iaframe.begin(), iaframe.end());
    return data;
}

static void test_iab_frame_size()
{
    IABEssenceParser parser;
    IABTestFrame frame;
    frame.sub_elements.push_back(iab_bed({0x10})); // not conditional, ChannelCount 2
    vector<unsigned char> data = iab_frame(frame);
    // Preamble: tag, length, 3 bytes. IAFrame: tag, length, ElementID, ElementSize, 4 header bytes, 4 bytes of Bed
    CHECK_EQ(data.size(), (size_t)(5 + 3 + 5 + 2 + 4 + 4));
    uint32_t size = (uint32_t)data.size();

    CHECK_EQ(parser.ParseFrameStart(data.data(), size), 0u);
    CHECK_EQ(parser.ParseFrameSize(data.data(), size), size);

    // more data is asked for until the whole frame is there
    uint32_t part;
    for (part = 0; part < size; part++)
        CHECK_EQ(parser.ParseFrameSize(data.data(), part), ESSENCE_PARSER_NULL_OFFSET);

    // the next frame does not change the size of the first
    vector<unsigned char> two = data;
    two.insert(two.end(), data.begin(), data.end());
    CHECK_EQ(parser.ParseFrameSize(two.data(), (uint32_t)two.size()), size);

    // the Preamble size counts
    frame.preamble_size = 300;
    data = iab_frame(frame);
    CHECK_EQ(parser.ParseFrameSize(data.data(), (uint32_t)data.size()), size + 297);

    // data that is no frame is an error, not the end of the input
    IABTestFrame bad = frame;
    bad.preamble_tag = 0x02;
    data = iab_frame(bad);
    CHECK_THROWS(parser.ParseFrameSize(data.data(), (uint32_t)data.size()));
    bad = frame;
    bad.iaframe_tag = 0x01;
    data = iab_frame(bad);
    CHECK_THROWS(parser.ParseFrameSize(data.data(), (uint32_t)data.size()));

    vector<unsigned char> raw;
    raw.push_back(0x01);
    append_u32_be(&raw, 0);
    raw.push_back(0x02);
    append_u32_be(&raw, 0); // IAFrameLength 0
    CHECK_THROWS(parser.ParseFrameSize(raw.data(), (uint32_t)raw.size()));
    raw[9] = 1;
    CHECK_EQ(parser.ParseFrameSize(raw.data(), (uint32_t)raw.size()), ESSENCE_PARSER_NULL_OFFSET);
    raw.push_back(0x00);
    CHECK_EQ(parser.ParseFrameSize(raw.data(), (uint32_t)raw.size()), 11u);

    // lengths that would wrap a 32-bit frame size
    raw.clear();
    raw.push_back(0x01);
    append_u32_be(&raw, 0xfffffff8);
    CHECK_THROWS(parser.ParseFrameSize(raw.data(), (uint32_t)raw.size()));
    raw.clear();
    raw.push_back(0x01);
    append_u32_be(&raw, 0);
    raw.push_back(0x02);
    append_u32_be(&raw, 0xfffffff8);
    CHECK_THROWS(parser.ParseFrameSize(raw.data(), (uint32_t)raw.size()));
}

static void test_iab_frame_info()
{
    IABEssenceParser parser;
    CHECK(!parser.HaveFrameRate());
    CHECK_THROWS(parser.GetFrameRate());
    CHECK_THROWS(parser.GetSampleRate());
    CHECK_THROWS(parser.GetBitDepth());

    // every code of ST 2098-2: SampleRate (Table 15), BitDepth (Table 16), FrameRate (Table 17)
    const int32_t frame_rates[][2] = {{24, 1}, {25, 1}, {30, 1},  {48, 1},  {50, 1},
                                      {60, 1}, {96, 1}, {100, 1}, {120, 1}, {24000, 1001}};
    uint8_t code;
    for (code = 0; code < 10; code++) {
        IABTestFrame frame;
        frame.frame_rate_code = code;
        frame.sample_rate_code = code & 1;
        frame.bit_depth_code = (code >> 1) & 1;
        frame.sub_elements.push_back(iab_bed({0x10}));
        vector<unsigned char> data = iab_frame(frame);
        CHECK_NO_THROW(parser.ParseFrameInfo(data.data(), (uint32_t)data.size()));
        CHECK(parser.HaveFrameRate());
        CHECK_EQ(parser.GetFrameRate().numerator, frame_rates[code][0]);
        CHECK_EQ(parser.GetFrameRate().denominator, frame_rates[code][1]);
        CHECK_EQ(parser.GetSampleRate().numerator, (code & 1) ? 96000 : 48000);
        CHECK_EQ(parser.GetSampleRate().denominator, 1);
        CHECK_EQ(parser.GetBitDepth(), ((code >> 1) & 1) ? 24u : 16u);
        CHECK_EQ(parser.GetChannelCount(), 2u);
    }

    // the channel count is the ChannelCount of the first BedDefinition, wherever it is
    IABTestFrame frame;
    frame.sub_elements.push_back(iab_element(0x101, vector<unsigned char>(20, 0x55))); // UserData, ElementID escape
    frame.sub_elements.push_back(iab_element(0x400, vector<unsigned char>(70000, 0))); // PCM, 32-bit ElementSize
    frame.sub_elements.push_back(iab_bed({0xff, 0xb0}));                               // conditional, use case 0xff, 6
    frame.sub_elements.push_back(iab_bed({0x10}));
    vector<unsigned char> data = iab_frame(frame);
    CHECK_NO_THROW(parser.ParseFrameInfo(data.data(), (uint32_t)data.size()));
    CHECK_EQ(parser.GetChannelCount(), 6u);

    // Plex(4) escape: 0 1111 00010000 is 16 channels
    frame = IABTestFrame();
    frame.sub_elements.push_back(iab_bed({0x78, 0x80}));
    data = iab_frame(frame);
    CHECK_NO_THROW(parser.ParseFrameInfo(data.data(), (uint32_t)data.size()));
    CHECK_EQ(parser.GetChannelCount(), 16u);

    // no BedDefinition (Objects only)
    frame = IABTestFrame();
    frame.sub_elements.push_back(iab_element(0x400, vector<unsigned char>(300, 0))); // 16-bit ElementSize
    data = iab_frame(frame);
    CHECK_NO_THROW(parser.ParseFrameInfo(data.data(), (uint32_t)data.size()));
    CHECK_EQ(parser.GetChannelCount(), 0u);
    CHECK_EQ(parser.GetBitDepth(), 24u);

    // no sub-elements at all
    data = iab_frame(IABTestFrame());
    CHECK_NO_THROW(parser.ParseFrameInfo(data.data(), (uint32_t)data.size()));
    CHECK_EQ(parser.GetChannelCount(), 0u);
}

// The message of the BMXException that ParseFrameInfo throws, or "no exception"
static string iab_parse_error(IABEssenceParser *parser, const unsigned char *data, uint32_t size)
{
    try {
        parser->ParseFrameInfo(data, size);
    } catch (const BMXException &ex) {
        return ex.what();
    }
    return "no exception";
}

// The frame is refused for the given reason and the values of the frame before it are gone
static void check_iab_frame_refused(const IABTestFrame &frame, const char *reason, size_t drop_bytes = 0)
{
    IABEssenceParser parser;
    IABTestFrame good;
    good.sub_elements.push_back(iab_bed({0x10}));
    vector<unsigned char> data = iab_frame(good);
    CHECK_NO_THROW(parser.ParseFrameInfo(data.data(), (uint32_t)data.size()));
    CHECK(parser.HaveFrameRate());

    data = iab_frame(frame);
    string message = iab_parse_error(&parser, data.data(), (uint32_t)(data.size() - drop_bytes));
    CHECK_MSG(message.find(reason) != string::npos, "expected '" + string(reason) + "', got '" + message + "'");
    CHECK(!parser.HaveFrameRate());
    CHECK_EQ(parser.GetChannelCount(), 0u);
}

static void test_iab_frame_info_errors()
{
    IABTestFrame good;
    good.sub_elements.push_back(iab_bed({0x10}));
    IABTestFrame frame;

    check_iab_frame_refused(good, "IAB frame is incomplete", 1);
    frame = good;
    frame.preamble_tag = 0x00;
    check_iab_frame_refused(frame, "not the Preamble tag");
    frame = good;
    frame.element_id = 0x10;
    check_iab_frame_refused(frame, "not the IAFrame ElementID");
    frame = good;
    frame.element_size_delta = 1;
    check_iab_frame_refused(frame, "IAFrame ElementSize is");
    frame = good;
    frame.element_size_delta = -1;
    check_iab_frame_refused(frame, "IAFrame ElementSize is");
    frame = good;
    frame.version = 2;
    check_iab_frame_refused(frame, "IAFrame Version is 2");
    frame = good;
    frame.version = 0;
    check_iab_frame_refused(frame, "IAFrame Version is 0");
    frame = good;
    frame.sample_rate_code = 2;
    check_iab_frame_refused(frame, "SampleRate code 2 is reserved");
    frame = good;
    frame.bit_depth_code = 2;
    check_iab_frame_refused(frame, "BitDepth code 2 is reserved");
    frame = good;
    frame.frame_rate_code = 10;
    check_iab_frame_refused(frame, "FrameRate code 10 is reserved");
    frame = good;
    frame.frame_rate_code = 15;
    check_iab_frame_refused(frame, "FrameRate code 15 is reserved");
    // a sub-element longer than the rest of the IAFrame
    frame = good;
    frame.sub_elements.push_back(iab_element(0x400, vector<unsigned char>(8, 0), 1));
    check_iab_frame_refused(frame, "runs past the IAFrame");
    // more sub-elements counted than present
    frame = good;
    frame.sub_element_count_delta = 1;
    check_iab_frame_refused(frame, "IAB frame ends inside");
    // a BedDefinition that ends before its ChannelCount
    frame = IABTestFrame();
    frame.sub_elements.push_back(iab_element(0x10, vector<unsigned char>(1, 0x01)));
    check_iab_frame_refused(frame, "IAB frame ends inside");
    // an IAFrame that ends inside its header
    vector<unsigned char> raw = {0x01, 0, 0, 0, 0, 0x02, 0, 0, 0, 3, 0x08, 0x01, 0x01};
    IABEssenceParser parser;
    string message = iab_parse_error(&parser, raw.data(), (uint32_t)raw.size());
    CHECK_MSG(message.find("IAB frame ends inside") != string::npos, "got '" + message + "'");
}

// The bytes of a string of '0' and '1', with zero bits up to the next byte; spaces are ignored
static vector<unsigned char> iab_bits(const string &bits)
{
    vector<unsigned char> data;
    size_t count = 0;
    size_t i;
    for (i = 0; i < bits.size(); i++) {
        if (bits[i] == ' ')
            continue;
        if (count % 8 == 0)
            data.push_back(0);
        if (bits[i] == '1')
            data.back() = (unsigned char)(data.back() | (0x80 >> (count % 8)));
        count++;
    }
    return data;
}

// BedDefinition or ObjectDefinition: the bits before AlignBits, then AudioDescription (with its text) and
// SubElementCount
static vector<unsigned char> iab_definition(uint32_t element_id, const string &bits, const string &description,
                                            unsigned char sub_element_count = 0)
{
    vector<unsigned char> payload = iab_bits(bits);
    payload.insert(payload.end(), description.begin(), description.end());
    payload.push_back(sub_element_count);
    return iab_element(element_id, payload);
}

static const char IAB_NO_DESCRIPTION[] = "\x01";

// SMPTE ST 2098-2 Table 6, one channel: MetaID, ConditionalBed, ChannelCount, ChannelID, AudioDataID,
// ChannelGainPrefix, ChannelDecorInfoExists, reserved
static const char IAB_BED_1[] = "00000001 0 0001 0000 00000001 00 0 0110000000";
static const char IAB_BED_1_CHANNEL_2[] = "00000001 0 0001 0010 00000001 00 0 0110000000";
static const char IAB_BED_1_ALWAYS[] = "00000001 1 11111111 0001 0000 00000001 00 0 0110000000";
static const char IAB_BED_1_HI[] = "00000001 1 00010000 0001 0000 00000001 00 0 0110000000";
// the same Bed with other audio metadata: a coded ChannelGain and a coded ChannelDecorCoef
static const char IAB_BED_1_GAIN[] = "00000001 0 0001 0000 00000010 10 0000000001 1 0000 10 00000001 0110000000";
static const char IAB_BED_2[] = "00000010 0 0001 0000 00000001 00 0 0110000000";

// SMPTE ST 2098-2 Table 8: MetaID, AudioDataID, ConditionalObject, reserved, then the pan sub blocks
static const char IAB_OBJECT_1[] = "00000001 00000001 0 0 ";
static const char IAB_OBJECT_1_ALWAYS[] = "00000001 00000001 1 1 11111111 0 ";
static const char IAB_OBJECT_1_HI[] = "00000001 00000001 1 1 00010000 0 ";

// Sub blocks after the first start with PanInfoExists. "rich" codes every optional field and changes the spread mode.
static string iab_pan_blocks(int count, bool rich)
{
    const string position(48, '0');
    string bits = "00 001 " + position + " 0 0 01 0000 00";
    int i;
    for (i = 1; i < count; i++) {
        if (!rich) {
            bits += " 0";
            continue;
        }
        bits += " 1 10 0000000001 001 " + position;
        bits += (i % 2) ? " 1 1 000000000001 0" : " 1 0 0";            // ObjectSnap, with and without a tolerance
        bits += " 1 00 01 10 0000000001 00 00 00 00 00 10 0000000001"; // ObjectZoneControl, nine zones
        const string spreads[] = {"00 00000001", "10 000000000001", "11 " + string(36, '1')};
        bits += " " + spreads[i % 3] + " 0000 10 00000001";
    }
    return bits;
}

typedef vector<vector<unsigned char>> IABSubElements;

// Checks frames with the given sub-elements in order. Returns the message of the first refusal, or "accepted".
static string check_imf_iab(const vector<IABSubElements> &frames, uint8_t frame_rate_code = 0,
                            uint8_t bit_depth_code = 1)
{
    IMFIABConstraints constraints;
    IABEssenceParser parser;
    size_t i;
    for (i = 0; i < frames.size(); i++) {
        IABTestFrame frame;
        frame.frame_rate_code = frame_rate_code;
        frame.bit_depth_code = bit_depth_code;
        frame.sub_elements = frames[i];
        vector<unsigned char> data = iab_frame(frame);
        try {
            parser.ParseFrameInfo(data.data(), (uint32_t)data.size());
            constraints.CheckFrame(data.data(), parser, (int64_t)i);
        } catch (const BMXException &ex) {
            return ex.what();
        }
    }
    return "accepted";
}

#define CHECK_IMF_IAB(expected, ...)                                                                                   \
    do {                                                                                                               \
        string result = check_imf_iab(__VA_ARGS__);                                                                    \
        CHECK_MSG(result.find(expected) != string::npos, "expected '" + string(expected) + "', got '" + result + "'"); \
    } while (0)

static void test_imf_iab_constraints()
{
    const vector<unsigned char> bed = iab_definition(0x10, IAB_BED_1, IAB_NO_DESCRIPTION);
    const vector<unsigned char> bed_2 = iab_definition(0x10, IAB_BED_2, IAB_NO_DESCRIPTION);
    const vector<unsigned char> pcm = iab_element(0x400, vector<unsigned char>(10, 0));
    const IABSubElements good = {bed, pcm};

    CHECK_IMF_IAB("accepted", {good, good});
    CHECK_IMF_IAB("requires 24 (SMPTE ST 2067-201 5.6.2)", {good}, 0, 0);
    CHECK_IMF_IAB("has an AudioDataDLC element", {good, {bed, iab_element(0x200, {0x01})}});
    CHECK_IMF_IAB("has a BedRemap element", {good, {bed, iab_element(0x20, {0x01})}});
    CHECK_IMF_IAB("has child elements in the BedDefinition with MetaID 1",
                  {{iab_definition(0x10, IAB_BED_1, IAB_NO_DESCRIPTION, 1), pcm}});
    CHECK_IMF_IAB("two BedDefinition elements with MetaID 1", {{bed, bed}});

    // Beds: gain and decorrelation may change, the configuration may not
    CHECK_IMF_IAB("accepted", {good, {iab_definition(0x10, IAB_BED_1_GAIN, IAB_NO_DESCRIPTION)}});
    CHECK_IMF_IAB("accepted", {{bed, bed_2}, {bed_2, bed}});
    const char *other_beds = "at position 1 has other BedDefinition elements than the first frame";
    CHECK_IMF_IAB(other_beds, {good, {pcm}});
    CHECK_IMF_IAB(other_beds, {good, {bed, bed_2}});
    CHECK_IMF_IAB(other_beds, {good, {bed_2}});
    CHECK_IMF_IAB(other_beds, {good, {iab_definition(0x10, IAB_BED_1_CHANNEL_2, IAB_NO_DESCRIPTION)}});
    CHECK_IMF_IAB(other_beds, {good, {iab_definition(0x10, IAB_BED_1_ALWAYS, IAB_NO_DESCRIPTION)}});
    CHECK_IMF_IAB(other_beds, {good, {iab_definition(0x10, IAB_BED_1, "\x02")}});
    const string text_a("\x80"
                        "A\0",
                        3);
    const string text_b("\x80"
                        "B\0",
                        3);
    CHECK_IMF_IAB("accepted", {{iab_definition(0x10, IAB_BED_1, text_a)}, {iab_definition(0x10, IAB_BED_1, text_a)}});
    CHECK_IMF_IAB(other_beds, {{iab_definition(0x10, IAB_BED_1, text_a)}, {iab_definition(0x10, IAB_BED_1, text_b)}});

    // conditional elements: Always Use only
    CHECK_IMF_IAB("accepted", {{iab_definition(0x10, IAB_BED_1_ALWAYS, IAB_NO_DESCRIPTION)}});
    CHECK_IMF_IAB("conditional BedDefinition with UseCase 0x10",
                  {{iab_definition(0x10, IAB_BED_1_HI, IAB_NO_DESCRIPTION)}});

    // Objects: 8, 4 and 2 pan sub blocks (ST 2098-2 Table 23) for the FrameRate codes 24, 48, 96 and 24000/1001
    const uint8_t rate_codes[] = {0, 3, 6, 9};
    const int block_counts[] = {8, 4, 2, 8};
    size_t r;
    for (r = 0; r < BMX_ARRAY_SIZE(rate_codes); r++) {
        const string plain = iab_pan_blocks(block_counts[r], false);
        const string rich = iab_pan_blocks(block_counts[r], true);
        const vector<unsigned char> object = iab_definition(0x40, IAB_OBJECT_1 + plain, IAB_NO_DESCRIPTION);

        // the pan metadata may change, and an Object may come and go
        CHECK_IMF_IAB("accepted",
                      {{object}, {iab_definition(0x40, IAB_OBJECT_1 + rich, IAB_NO_DESCRIPTION)}, {}, {object}},
                      rate_codes[r]);
        CHECK_IMF_IAB("of the ObjectDefinition with MetaID 1",
                      {{object}, {}, {iab_definition(0x40, IAB_OBJECT_1 + rich, "\x02")}}, rate_codes[r]);
        CHECK_IMF_IAB("of the ObjectDefinition with MetaID 1",
                      {{object}, {iab_definition(0x40, IAB_OBJECT_1_ALWAYS + plain, IAB_NO_DESCRIPTION)}},
                      rate_codes[r]);
        CHECK_IMF_IAB("conditional ObjectDefinition with UseCase 0x10",
                      {{iab_definition(0x40, IAB_OBJECT_1_HI + plain, IAB_NO_DESCRIPTION)}}, rate_codes[r]);
        CHECK_IMF_IAB("two ObjectDefinition elements with MetaID 1", {{object, object}}, rate_codes[r]);
        CHECK_IMF_IAB("has child elements in the ObjectDefinition with MetaID 1",
                      {{iab_definition(0x40, IAB_OBJECT_1 + rich, IAB_NO_DESCRIPTION, 1)}}, rate_codes[r]);
        // a Bed and an Object may share a MetaID
        CHECK_IMF_IAB("accepted", {{bed, object}}, rate_codes[r]);
    }

    // definitions that end early
    CHECK_IMF_IAB("at position 1 has an unreadable ObjectDefinition", {{}, {iab_element(0x40, {0x01})}});
    CHECK_IMF_IAB("at position 0 has an unreadable BedDefinition", {{iab_definition(0x10, IAB_BED_1, "\x80")}});
    // and late: 3 bytes in the element after a SubElementCount of 0
    CHECK_IMF_IAB("has 3 bytes after the end of the BedDefinition with MetaID 1",
                  {{iab_definition(0x10, IAB_BED_1, string("\x01\0\0\0", 4))}});

    // an element beyond the SubElementCount of the IAFrame
    IABTestFrame frame;
    frame.sub_elements = {bed, iab_element(0x200, {0x01})};
    frame.sub_element_count_delta = -1;
    vector<unsigned char> data = iab_frame(frame);
    IABEssenceParser parser;
    CHECK_NO_THROW(parser.ParseFrameInfo(data.data(), (uint32_t)data.size()));
    CHECK_EQ(parser.GetTrailingSize(), 5u); // ElementID 0x200 takes 3 bytes, ElementSize 1 and the value 1
    IMFIABConstraints constraints;
    CHECK_THROWS(constraints.CheckFrame(data.data(), parser, 0));
}

void unit_test::get_essence_parser_tests(vector<TestCase> *tests)
{
    const TestCase cases[] = {
        UNIT_TEST_CASE(test_avc_bit_buffer),       UNIT_TEST_CASE(test_avc_sps_sample_aspect_ratio),
        UNIT_TEST_CASE(test_avc_sps_frame_rate),   UNIT_TEST_CASE(test_avc_poc_type_1),
        UNIT_TEST_CASE(test_avc_poc_type_0_range), UNIT_TEST_CASE(test_mpeg2_frame_rate_extension),
        UNIT_TEST_CASE(test_vc2_bit_buffer),       UNIT_TEST_CASE(test_j2c_parser),
        UNIT_TEST_CASE(test_jxs_component_table),  UNIT_TEST_CASE(test_iab_frame_size),
        UNIT_TEST_CASE(test_iab_frame_info),       UNIT_TEST_CASE(test_iab_frame_info_errors),
        UNIT_TEST_CASE(test_imf_iab_constraints),
    };
    tests->insert(tests->end(), cases, cases + BMX_ARRAY_SIZE(cases));
}
