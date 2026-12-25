/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

// Unit tests of the common utilities, the timecode and the bit and byte buffers

#include <cstring>
#include <cinttypes>
#include <cstdio>

#include <libMXF++/MXF.h>

#include <bmx/BMXException.h>
#include <bmx/BMXTypes.h>
#include <bmx/BitBuffer.h>
#include <bmx/ByteArray.h>
#include <bmx/ByteBuffer.h>
#include <bmx/MXFUtils.h>
#include <bmx/SHA1.h>
#include <bmx/URI.h>
#include <bmx/Utils.h>
#include <bmx/st436/RDD6BitBuffer.h>
#include <bmx/st436/RDD6Metadata.h>

#include "st436/RDD6MetadataXML.h"

#include "unit_test.h"

using namespace std;
using namespace bmx;
using namespace unit_test;

static string timestamp_text(const Timestamp &ts)
{
    char buffer[64];
    snprintf(buffer, sizeof(buffer), "%d-%u-%u %u:%u:%u.%u", ts.year, ts.month, ts.day, ts.hour, ts.min, ts.sec,
             ts.qmsec);
    return buffer;
}

static bool timestamp_equal(const Timestamp &left, const Timestamp &right)
{
    return left.year == right.year && left.month == right.month && left.day == right.day && left.hour == right.hour &&
           left.min == right.min && left.sec == right.sec && left.qmsec == right.qmsec;
}

// Reference sample position for a frame position: the sum of the sample sequence entries for
// frames [0, position) or minus the sum for frames [position, 0)
static int64_t ref_higher_position(int64_t position, const vector<uint32_t> &sequence)
{
    int64_t size = (int64_t)sequence.size();
    int64_t result = 0;
    if (position >= 0) {
        for (int64_t i = 0; i < position; i++)
            result += sequence[(size_t)(i % size)];
    } else {
        for (int64_t i = position; i < 0; i++)
            result -= sequence[(size_t)(((i % size) + size) % size)];
    }
    return result;
}

static void test_utils_sequence_conversion()
{
    vector<uint32_t> sequence;
    sequence.push_back(1602);
    sequence.push_back(1601);
    sequence.push_back(1602);
    sequence.push_back(1601);
    sequence.push_back(1602);

    // known values, including negative positions which used an unsigned division before
    CHECK_EQ(convert_position_higher(0, sequence), 0);
    CHECK_EQ(convert_position_higher(7, sequence), 8008 + 1602 + 1601);
    CHECK_EQ(convert_position_higher(-1, sequence), -1602);
    CHECK_EQ(convert_position_higher(-6, sequence), -8008 - 1602);
    CHECK_EQ(convert_position_higher(-5, sequence, 8008), -8008);

    int64_t p;
    for (p = -23; p <= 23; p++) {
        int64_t higher = ref_higher_position(p, sequence);
        CHECK_EQ(convert_position_higher(p, sequence), higher);
        CHECK_EQ(convert_position_lower(higher, sequence), p);
        int64_t abs_p = p >= 0 ? p : -p;
        CHECK_EQ(convert_duration_higher(abs_p, sequence), ref_higher_position(abs_p, sequence));

        int64_t d;
        for (d = 0; d <= 11; d++) {
            char where[64];
            snprintf(where, sizeof(where), "duration %" PRId64 " at position %" PRId64, d, p);
            int64_t higher_duration = ref_higher_position(p + d, sequence) - higher;
            int64_t actual_higher = convert_duration_higher(d, p, sequence);
            int64_t actual_lower = convert_duration_lower(higher_duration, higher, sequence);
            CHECK_MSG(actual_higher == higher_duration, where);
            CHECK_MSG(actual_lower == d, where);
        }
    }
    CHECK_EQ(convert_duration_lower(8008 * 2 + 1602, sequence), 11);
}

static void test_utils_init_timestamp()
{
    Timestamp ts;
    CHECK(init_timestamp(&ts, 0, 0, 0, 0, 0, 0, 0));
    Timestamp zero = {0, 0, 0, 0, 0, 0, 0};
    CHECK_MSG(timestamp_equal(ts, zero), timestamp_text(ts));
    CHECK(init_timestamp(&ts, 9999, 12, 31, 23, 59, 59, 249));
    Timestamp max = {9999, 12, 31, 23, 59, 59, 249};
    CHECK_MSG(timestamp_equal(ts, max), timestamp_text(ts));

    // an invalid value leaves the timestamp unchanged
    const int64_t invalid[][7] = {
        {-1, 1, 1, 0, 0, 0, 0},         {10000, 1, 1, 0, 0, 0, 0}, {INT64_MAX, 1, 1, 0, 0, 0, 0},
        {INT64_MIN, 1, 1, 0, 0, 0, 0},  {2026, -1, 1, 0, 0, 0, 0}, {2026, 13, 1, 0, 0, 0, 0},
        {2026, 256 + 1, 1, 0, 0, 0, 0}, // 1 if narrowed to uint8_t before the check
        {2026, 1, -1, 0, 0, 0, 0},      {2026, 1, 32, 0, 0, 0, 0}, {2026, 1, 1, -1, 0, 0, 0},
        {2026, 1, 1, 24, 0, 0, 0},      {2026, 1, 1, 0, -1, 0, 0}, {2026, 1, 1, 0, 60, 0, 0},
        {2026, 1, 1, 0, 0, -1, 0},      {2026, 1, 1, 0, 0, 60, 0}, {2026, 1, 1, 0, 0, 0, -1},
        {2026, 1, 1, 0, 0, 0, 250},
    };
    const Timestamp before = {1999, 2, 3, 4, 5, 6, 7};
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(invalid); i++) {
        ts = before;
        char where[32];
        snprintf(where, sizeof(where), "invalid timestamp %u", (unsigned int)i);
        CHECK_MSG(!init_timestamp(&ts, invalid[i][0], invalid[i][1], invalid[i][2], invalid[i][3], invalid[i][4],
                                  invalid[i][5], invalid[i][6]),
                  where);
        CHECK_MSG(timestamp_equal(ts, before), string(where) + " changed it to " + timestamp_text(ts));
    }

    Timestamp now = generate_timestamp_now();
    Timestamp copy;
    CHECK(init_timestamp(&copy, now.year, now.month, now.day, now.hour, now.min, now.sec, now.qmsec));
    CHECK(timestamp_equal(copy, now));
    CHECK(now.year >= 2000);
}

static void test_utils_reduce_rational_u64()
{
    const Rational before = {7, 9};
    Rational result = before;

    // a zero numerator or denominator gives the zero rational
    CHECK(reduce_rational_u64(0, 5, &result));
    CHECK_EQ(result, ZERO_RATIONAL);
    result = before;
    CHECK(reduce_rational_u64(7, 0, &result));
    CHECK_EQ(result, ZERO_RATIONAL);

    Rational expected;
    CHECK(reduce_rational_u64(6, 4, &result));
    expected.numerator = 3;
    expected.denominator = 2;
    CHECK_EQ(result, expected);
    CHECK(reduce_rational_u64(UINT64_C(0x8000000000000000), UINT64_C(0x4000000000000000) * 3, &result));
    expected.numerator = 2;
    expected.denominator = 3;
    CHECK_EQ(result, expected);
    CHECK(reduce_rational_u64(UINT64_MAX, UINT64_MAX, &result));
    expected.numerator = 1;
    expected.denominator = 1;
    CHECK_EQ(result, expected);
    CHECK(reduce_rational_u64((uint64_t)INT32_MAX << 20, UINT64_C(1) << 20, &result));
    expected.numerator = INT32_MAX;
    expected.denominator = 1;
    CHECK_EQ(result, expected);
    CHECK(reduce_rational_u64(UINT64_C(1) << 40, UINT64_C(1) << 20, &result));
    expected.numerator = 1 << 20;
    expected.denominator = 1;
    CHECK_EQ(result, expected);

    // a reduced value that doesn't fit int32_t leaves the result unchanged
    const uint64_t too_large[][2] = {
        {(uint64_t)INT32_MAX + 1, 1},          {1, (uint64_t)INT32_MAX + 1},
        {UINT64_C(1) << 40, UINT64_C(1) << 8}, {UINT64_MAX, 1},
        {UINT64_MAX - 1, UINT64_MAX},
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(too_large); i++) {
        result = before;
        char where[32];
        snprintf(where, sizeof(where), "too large rational %u", (unsigned int)i);
        CHECK_MSG(!reduce_rational_u64(too_large[i][0], too_large[i][1], &result), where);
        CHECK_MSG(result == before, string(where) + " changed it to " + unit_test::value_text(result));
    }

    Rational rate_25 = {25, 1};
    Rational rate_2997 = {30000, 1001};
    CHECK_EQ(get_system_item_cp_rate(rate_25), 2 << 1);
    CHECK_EQ(get_system_item_cp_rate(rate_2997), (3 << 1) | 1);
}

static void test_utils_reduce_rational()
{
    const int32_t values[][4] = {
        {50, 2, 25, 1},
        {-50, 2, -25, 1},
        {50, -2, -25, 1},
        {-50, -2, 25, 1},
        {0, 5, 0, 1},
        {5, 0, 0, 1},
        {30000, 1001, 30000, 1001},
        // INT32_MIN / -1 has no int32_t result; the value is returned as it is when the reduced one does not fit
        {INT32_MIN, 2, INT32_MIN / 2, 1},
        {INT32_MIN, 1, INT32_MIN, 1},
        {INT32_MIN, INT32_MIN, 1, 1},
        {INT32_MIN, -1, INT32_MIN, -1},
        {1, INT32_MIN, 1, INT32_MIN},
        {2, INT32_MIN, -1, 1 << 30},
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(values); i++) {
        Rational input = {values[i][0], values[i][1]};
        Rational expected = {values[i][2], values[i][3]};
        CHECK_EQ(reduce_rational(input), expected);
    }
}

static void test_utils_slow_rate()
{
    // less than one edit unit per two seconds: the rounded rate is 0, which was a divisor
    Rational rate_slow = {1, 3};
    Rational rate_25 = {25, 1};
    CHECK_EQ(get_rounded_tc_base(rate_slow), 0);
    CHECK_EQ(get_duration_string(25, rate_slow), "00:01:15:00");
    CHECK_EQ(get_generic_duration_string_2(25, rate_slow), "00:01:15:00 @0Hz");
    CHECK_EQ(get_duration_string(1526, rate_25), "00:01:01:01");
    CHECK_EQ(get_generic_duration_string_2(1526, rate_25), "00:01:01:01 @25Hz");
    CHECK_EQ(convert_tc_offset(rate_slow, 2, 25), 150);
    CHECK_EQ(convert_tc_offset(rate_25, 2, 50), 4);

    Timecode tc(rate_slow, false, 10, 0, 0, 0);
    tc.AddDuration(false, 0, 0, 1, 1);
    CHECK_EQ(tc.GetOffset(), 0);

    Rational rate_zero = {0, 1};
    Rational rate_no_denominator = {25, 0};
    CHECK_EQ(get_rounded_tc_base(rate_no_denominator), 0);
    CHECK_THROWS(convert_position(rate_zero, 5, rate_25, ROUND_AUTO));
    CHECK_EQ(convert_position(rate_zero, 0, rate_25, ROUND_AUTO), 0);
}

static void test_sha1_file()
{
    // the digest has 20 bytes and was written to a buffer of 16
    string filename = work_path("unit_sha1.bin");
    FILE *file = fopen(filename.c_str(), "wb");
    CHECK(file != 0);
    if (!file)
        return;
    CHECK_EQ(fwrite("abc", 1, 3, file), (size_t)3);
    fclose(file);
    CHECK_EQ(sha1_calc_file(filename), "a9993e364706816aba3e25717850c26c9cd0d89d"); // FIPS 180 example
    remove(filename.c_str());
}

static void test_utils_sign_extend()
{
    // no bits: no sign bit
    CHECK_EQ(sign_extend(0, 0), 0);
    CHECK_EQ(sign_extend(UINT64_MAX, 0), 0);

    // 1 bit
    CHECK_EQ(sign_extend(0, 1), 0);
    CHECK_EQ(sign_extend(1, 1), -1);
    CHECK_EQ(sign_extend(2, 1), 0); // bits above num_bits are ignored
    CHECK_EQ(sign_extend(0xff, 1), -1);

    CHECK_EQ(sign_extend(0x7f, 8), 127);
    CHECK_EQ(sign_extend(0x80, 8), -128);
    CHECK_EQ(sign_extend(0x1ff, 8), -1);
    CHECK_EQ(sign_extend(0x800, 12), -2048);
    CHECK_EQ(sign_extend(0x7ff, 12), 2047);

    // 63 bits
    CHECK_EQ(sign_extend(UINT64_C(0x3fffffffffffffff), 63), INT64_C(0x3fffffffffffffff));
    CHECK_EQ(sign_extend(UINT64_C(0x4000000000000000), 63), -INT64_C(0x4000000000000000));
    CHECK_EQ(sign_extend(UINT64_C(0x7fffffffffffffff), 63), -1);
    CHECK_EQ(sign_extend(UINT64_C(0xbfffffffffffffff), 63), INT64_C(0x3fffffffffffffff));

    // 64 bits: the conversion of values above INT64_MAX
    CHECK_EQ(sign_extend(UINT64_C(0x7fffffffffffffff), 64), INT64_MAX);
    CHECK_EQ(sign_extend(UINT64_C(0x8000000000000000), 64), INT64_MIN);
    CHECK_EQ(sign_extend(UINT64_MAX, 64), -1);
    CHECK_EQ(sign_extend(UINT64_MAX - 1, 64), -2);
}

static void test_utils_strings()
{
    // bytes >= 0x80 must pass through unchanged (they were negative char values before)
    string high_bytes = "\xC9"
                        "Ab\xE9\x80\xFF";
    CHECK_EQ(lowercase(high_bytes), "\xC9"
                                    "ab\xE9\x80\xFF");
    CHECK_EQ(uppercase(high_bytes), "\xC9"
                                    "AB\xE9\x80\xFF");
    CHECK_EQ(lowercase("MiXeD_09"), "mixed_09");
    CHECK_EQ(uppercase("MiXeD_09"), "MIXED_09");

    CHECK_EQ(trim_string(" \t\xE9 x\xA0 \n"), "\xE9 x\xA0");
    CHECK_EQ(trim_string("\xFF"), "\xFF");
    CHECK_EQ(trim_string("   "), "");
    CHECK_EQ(trim_string(""), "");
}

static void test_utils_smpte_timecode()
{
    // 10:11:12:13 non-drop at 25 Hz
    unsigned char smpte_tc[4] = {0x13, 0x12, 0x11, 0x10};
    Rational rate_25 = {25, 1};
    Timecode tc = decode_smpte_timecode(rate_25, smpte_tc, 4);
    CHECK_EQ(tc.GetHour(), 10);
    CHECK_EQ(tc.GetMin(), 11);
    CHECK_EQ(tc.GetSec(), 12);
    CHECK_EQ(tc.GetFrame(), 13);
    CHECK_EQ(tc.GetOffset(), ((10 * 60 + 11) * 60 + 12) * 25 + 13);
}

static void test_timecode()
{
    Rational rate_25 = {25, 1};
    Rational rate_2997 = {30000, 1001};

    // a negative hour used to wrap through uint32_t arithmetic
    Timecode tc(rate_25, false, -1, 0, 0, 0);
    CHECK_EQ(tc.GetOffset(), -90000);
    tc.Init(rate_25, false, 0, -1, 0, 0);
    CHECK_EQ(tc.GetOffset(), -1500);

    // drop frame: 30 * 60 - 2 = 1798 frames per minute, 17982 per 10 minutes
    Timecode df(rate_2997, true, 0, 1, 0, 2);
    CHECK_EQ(df.GetOffset(), 1800);
    df.Init(rate_2997, true, 0, 10, 0, 0);
    CHECK_EQ(df.GetOffset(), 17982);
    df.Init(rate_2997, true, 1, 0, 0, 0);
    CHECK_EQ(df.GetOffset(), 107892);
    df.Init(rate_2997, true, 0, 11, 0, 2);
    CHECK_EQ(df.GetOffset(), 17982 + 1800);
    df.Init(rate_2997, true, 0, -11, 0, 2);
    CHECK_EQ(df.GetOffset(), -17982 - 1798 + 2);
}

static void test_bit_buffer()
{
    // GetBits signed with 0 bits: no sign bit to extend
    unsigned char data[8] = {0xff, 0x80, 0x00, 0x01, 0xa5, 0x5a, 0x00, 0xff};
    {
        GetBitBuffer buffer(data, sizeof(data));
        int64_t i64 = -1;
        CHECK(buffer.GetBits(0, &i64));
        CHECK_EQ(i64, 0);
        int8_t i8 = 0;
        CHECK(buffer.GetBits(4, &i8));
        CHECK_EQ(i8, -1);
        int16_t i16 = 0;
        CHECK(buffer.GetBits(12, &i16));
        CHECK_EQ(i16, -128);
        int32_t i32 = 0;
        CHECK(buffer.GetBits(16, &i32));
        CHECK_EQ(i32, 1);
        CHECK(buffer.GetBits(8, &i8));
        CHECK_EQ(i8, (int8_t)0xa5);
        CHECK(buffer.GetBits(8, &i16));
        CHECK_EQ(i16, 0x5a);
    }
    {
        // more bits than the value holds, although the buffer has them
        unsigned char long_data[16] = {0};
        GetBitBuffer buffer(long_data, sizeof(long_data));
        uint64_t u64 = 0;
        CHECK(!buffer.GetBits(65, &u64));
        CHECK(!buffer.GetBits(100, &u64));
        CHECK(buffer.GetBits(64, &u64));
    }
    {
        RDD6GetBitBuffer buffer(data, 4, &data[4], 4);
        int64_t i64 = -1;
        CHECK(buffer.GetBits(0, &i64));
        CHECK_EQ(i64, 0);
        int8_t i8 = 0;
        CHECK(buffer.GetBits(4, &i8));
        CHECK_EQ(i8, -1);
        int16_t i16 = 0;
        CHECK(buffer.GetBits(12, &i16));
        CHECK_EQ(i16, -128);
    }

    // PutBits(int64) with 0 bits writes nothing; a negative value is masked to num_bits
    {
        ByteArray bytes;
        PutBitBuffer buffer(&bytes);
        buffer.PutBits(0, (int64_t)-1);
        CHECK_EQ(buffer.GetSize(), 0);
        buffer.PutBits(0, (uint64_t)1);
        CHECK_EQ(buffer.GetSize(), 0);
        buffer.PutBits(4, (int64_t)-2);
        buffer.PutBits(4, (int64_t)3);
        buffer.PutBits(8, (int8_t)-1);
        buffer.PutBits(16, (int16_t)-2);
        buffer.PutBits(32, (int32_t)-3);
        CHECK_EQ(buffer.GetSize(), 8);
        CHECK_EQ(bytes.GetBytes()[0], 0xe3);
        CHECK_EQ(bytes.GetBytes()[1], 0xff);
        CHECK_EQ(bytes.GetBytes()[2], 0xff);
        CHECK_EQ(bytes.GetBytes()[3], 0xfe);
        CHECK_EQ(bytes.GetBytes()[7], 0xfd);
    }

    // PutBits when the buffer is exactly full and the bits fit in the partially written last byte
    {
        unsigned char rw_bytes[1] = {0};
        PutBitBuffer buffer(rw_bytes, sizeof(rw_bytes));
        buffer.PutBits(4, (uint8_t)0x0a);
        buffer.PutBits(4, (uint8_t)0x05);
        CHECK_EQ(rw_bytes[0], 0xa5);
        CHECK_EQ(buffer.GetSize(), 1);
        CHECK_THROWS(buffer.PutBits(4, (uint8_t)0x01));
    }
    {
        ByteArray bytes;
        PutBitBuffer buffer(&bytes);
        unsigned char fill[255];
        memset(fill, 0x11, sizeof(fill));
        buffer.PutBytes(fill, sizeof(fill));
        buffer.PutBits(4, (uint8_t)0x0c);
        CHECK_EQ(bytes.GetSize(), bytes.GetAllocatedSize());
        buffer.PutBits(4, (uint8_t)0x03);
        CHECK_EQ(bytes.GetSize(), 256);
        CHECK_EQ(bytes.GetBytes()[255], 0xc3);
    }
}

static void test_rdd6()
{
    // a data segment size of 256 used to loop forever with a uint8_t counter
    vector<unsigned char> payload(256, 0x01);
    RDD6DataSegment segment;
    segment.id = RDD6DataSegment::DS_DOLBY_E_COMPLETE;
    segment.size = 256;
    segment.payload = &payload[0];
    CHECK_EQ(segment.CalcChecksum(), 0); // 0 (size byte) + 256 * 1 = 0x100
    segment.size = 255;
    CHECK_EQ(segment.CalcChecksum(), (uint8_t)(0 - (255 + 255)));
    segment.size = 257;
    CHECK_THROWS(segment.CalcChecksum());

    // ST 2020 data count is limited to 255 bytes: sync segment (9 bytes) + data segment (3 + size)
    // + end id (1 byte) for the first sub-frame
    uint16_t sizes[3] = {241, 242, 243};
    int i;
    for (i = 0; i < 3; i++) {
        RDD6MetadataFrame frame;
        frame.first_sub_frame = new RDD6MetadataSubFrame(true);
        frame.first_sub_frame->sync_segment.start_subframe_sync_word = RDD6MetadataSubFrame::FIRST_SUBFRAME_SYNC_WORD;
        frame.first_sub_frame->sync_segment.revision_id = 1;
        frame.first_sub_frame->sync_segment.originator_id = 0;
        frame.first_sub_frame->sync_segment.originator_address = 0;
        frame.first_sub_frame->sync_segment.frame_count = 0;
        frame.first_sub_frame->sync_segment.reserved = 0;
        RDD6DataSegment *data_segment = new RDD6DataSegment();
        data_segment->id = RDD6DataSegment::DS_DOLBY_DIGITAL_COMPLETE;
        data_segment->size = sizes[i];
        data_segment->payload = &payload[0];
        data_segment->checksum = 0;
        frame.first_sub_frame->data_segments.push_back(data_segment);

        ByteArray data; // starts unallocated: the frame grows it while it is being constructed
        uint32_t expected_size = 9u + 3u + sizes[i] + 1u;
        if (expected_size <= 255) {
            CHECK_NO_THROW(frame.ConstructST2020(&data, 0x01, true));
            CHECK_EQ(data.GetSize(), 3 + expected_size);
            if (data.GetSize() >= 3) {
                CHECK_EQ(data.GetBytes()[0], 0x45);
                CHECK_EQ(data.GetBytes()[1], 0x01);
                CHECK_EQ(data.GetBytes()[2], expected_size);
            }
        } else {
            CHECK_THROWS(frame.ConstructST2020(&data, 0x01, true));
        }
    }

    // enum values outside 0..255 are rejected
    const XMLEnumInfo enum_info[] = {
        {"zero", 0}, {"max", 255}, {"too_big", 256}, {"negative", -1}, {0, 0},
    };
    CHECK_EQ(parse_xml_enum("test", enum_info, "zero"), 0);
    CHECK_EQ(parse_xml_enum("test", enum_info, "max"), 255);
    CHECK_THROWS(parse_xml_enum("test", enum_info, "too_big"));
    CHECK_THROWS(parse_xml_enum("test", enum_info, "negative"));
    CHECK_THROWS(parse_xml_enum("test", enum_info, "unknown"));

    uint8_t tc_1_e = 0, tc_2_e = 0;
    uint16_t tc_1 = 0, tc_2 = 0;
    CHECK_NO_THROW(parse_xml_timecode("test", "23:59:59:29+0/64", &tc_1_e, &tc_2_e, &tc_1, &tc_2));
    CHECK_EQ(tc_1, (23 << 9) | (59 << 3) | (59 >> 3));
    CHECK_EQ(tc_2, ((59 & 0x07) << 11) | (29 << 6));
}

static void test_byte_buffer()
{
    const unsigned char data[4] = {0x12, 0x34, 0x56, 0x78};
    ByteBuffer big_endian(data, sizeof(data), true);
    CHECK_EQ(big_endian.GetUInt16(), 0x1234);
    CHECK_EQ(big_endian.GetUInt16(), 0x5678);
    ByteBuffer little_endian(data, sizeof(data), false);
    CHECK_EQ(little_endian.GetUInt16(), 0x3412);
    CHECK_EQ(little_endian.GetUInt16(), 0x7856);
    CHECK_THROWS(little_endian.GetUInt16());
}

static void test_uri_segments()
{
    URI uri;
    CHECK(uri.Parse("http://host/first/second/last.mxf"));
    CHECK_EQ(uri.GetNumSegments(), 3);
    CHECK_EQ(uri.GetFirstSegment(), "first");
    CHECK_EQ(uri.GetSegment(1), "second");
    CHECK_EQ(uri.GetLastSegment(), "last.mxf");
    CHECK_EQ(uri.GetSegment(3), "");
}

void unit_test::get_common_tests(vector<TestCase> *tests)
{
    const TestCase cases[] = {
        UNIT_TEST_CASE(test_utils_sequence_conversion),
        UNIT_TEST_CASE(test_utils_init_timestamp),
        UNIT_TEST_CASE(test_utils_reduce_rational_u64),
        UNIT_TEST_CASE(test_utils_reduce_rational),
        UNIT_TEST_CASE(test_utils_slow_rate),
        UNIT_TEST_CASE(test_sha1_file),
        UNIT_TEST_CASE(test_utils_sign_extend),
        UNIT_TEST_CASE(test_utils_strings),
        UNIT_TEST_CASE(test_utils_smpte_timecode),
        UNIT_TEST_CASE(test_timecode),
        UNIT_TEST_CASE(test_bit_buffer),
        UNIT_TEST_CASE(test_rdd6),
        UNIT_TEST_CASE(test_byte_buffer),
        UNIT_TEST_CASE(test_uri_segments),
    };
    tests->insert(tests->end(), cases, cases + BMX_ARRAY_SIZE(cases));
}
