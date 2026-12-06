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

// Unit tests of the app helpers that are part of the bmx library

#include <cstring>

#include <map>

#include <libMXF++/MXF.h>

#include <bmx/BMXException.h>
#include <bmx/EssenceType.h>
#include <bmx/Utils.h>
#include <bmx/apps/ADMCHNATextFileHelper.h>
#include <bmx/apps/AS11Helper.h>
#include <bmx/apps/AppUtils.h>
#include <bmx/apps/TimedTextManifestParser.h>
#include <bmx/wave/WaveCHNA.h>

#include "unit_test.h"

using namespace std;
using namespace bmx;
using namespace unit_test;


static void test_app_utils_frame_rate_and_timecode()
{
    Rational rate;
    CHECK(parse_frame_rate("2147483647/1", &rate));
    CHECK_EQ(rate.numerator, INT32_MAX);
    CHECK_EQ(rate.denominator, 1);
    CHECK(!parse_frame_rate("2147483648/1", &rate));
    CHECK(!parse_frame_rate("25/2147483648", &rate));
    CHECK(parse_frame_rate("2147483647", &rate));
    CHECK_EQ(rate.numerator, INT32_MAX);
    CHECK(!parse_frame_rate("2147483648", &rate));
    CHECK(parse_frame_rate("50", &rate));
    CHECK_EQ(rate.numerator, 50);
    CHECK_EQ(rate.denominator, 1);

    Rational rate_25 = {25, 1};
    Timecode tc;
    CHECK(parse_timecode("10:00:00:00", rate_25, &tc));
    CHECK_EQ(tc.GetOffset(), 900000);
    CHECK(parse_timecode("32767:0:0:0", rate_25, &tc));
    CHECK(!parse_timecode("32768:00:00:00", rate_25, &tc));
    CHECK(!parse_timecode("00:32768:00:00", rate_25, &tc));
    CHECK(!parse_timecode("00:00:32768:00", rate_25, &tc));
    CHECK(!parse_timecode("00:00:00:32768", rate_25, &tc));
    CHECK(!parse_timecode("-1:00:00:00", rate_25, &tc));
    CHECK(!parse_timecode("00:-1:00:00", rate_25, &tc));
    CHECK(!parse_timecode("00:00:-1:00", rate_25, &tc));
    CHECK(!parse_timecode("00:00:00:-1", rate_25, &tc));

    tc.Init(rate_25, false, 1, 0, 0, 0);
    CHECK(init_timecode(&tc, rate_25, false, 0, 0, 1, 0));
    CHECK_EQ(tc.GetOffset(), 25);
    CHECK(!init_timecode(&tc, rate_25, false, 0, 0, 0, INT16_MAX + 1));
    CHECK_EQ(tc.GetOffset(), 25); // unchanged
    CHECK(add_timecode_duration(&tc, false, 0, 0, 1, 0));
    CHECK_EQ(tc.GetOffset(), 50);
    CHECK(!add_timecode_duration(&tc, false, -1, 0, 0, 0));
    CHECK(!add_timecode_duration(&tc, false, 0, 0, 0, INT16_MAX + 1));
    CHECK_EQ(tc.GetOffset(), 50); // unchanged

    int64_t position = 0;
    Timecode start_tc(rate_25, false, 10, 0, 0, 0);
    CHECK(parse_position("10:00:01:00", start_tc, rate_25, &position));
    CHECK_EQ(position, 25);
    CHECK(!parse_position("10:00:40000:00", start_tc, rate_25, &position));
}

static void test_app_utils_partition_interval()
{
    Rational rate_25 = {25, 1};
    int64_t partition_interval = 0;
    CHECK(parse_partition_interval("2s", rate_25, &partition_interval));
    CHECK_EQ(partition_interval, 50);
    CHECK(parse_partition_interval("0.5s", rate_25, &partition_interval));
    CHECK_EQ(partition_interval, 12);
    CHECK(parse_partition_interval("0s", rate_25, &partition_interval));
    CHECK_EQ(partition_interval, 0);
    CHECK(parse_partition_interval("100", rate_25, &partition_interval));
    CHECK_EQ(partition_interval, 100);
    // 2^58 * 25 < 2^63; both are exact in float and double
    CHECK(parse_partition_interval("288230376151711744s", rate_25, &partition_interval));
    CHECK_EQ(partition_interval, INT64_C(288230376151711744) * 25);

    // non-finite, negative and >= 2^63 frame counts are rejected and leave the value unchanged
    const char *invalid[] = {"nans", "NaNs", "infs", "-infs", "1e30s", "4e17s", "-1s", "-0.5s", "1sx", "xs", "s"};
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(invalid); i++) {
        partition_interval = 7;
        CHECK_MSG(!parse_partition_interval(invalid[i], rate_25, &partition_interval), invalid[i]);
        CHECK_MSG(partition_interval == 7, invalid[i]);
    }
    // the frame rate takes the count over 2^63
    Rational rate_max = {INT32_MAX, 1};
    CHECK(!parse_partition_interval("5e9s", rate_max, &partition_interval));
}

static void test_app_utils_parse_values()
{
    Timestamp timestamp;
    CHECK(parse_timestamp("2026-12-06T10:20:30:249", &timestamp));
    CHECK_EQ(timestamp.qmsec, 249);
    CHECK(!parse_timestamp("2026-12-06T10:20:30:250", &timestamp));
    CHECK(!parse_timestamp("2026-13-06T10:20:30:0", &timestamp));
    CHECK(!parse_timestamp("2026-12-06T24:20:30:0", &timestamp));
    CHECK(!parse_timestamp("70000-12-06T10:20:30:0", &timestamp));

    mxfProductVersion version;
    CHECK(parse_product_version("65535.65535.65535.65535.6", &version));
    CHECK_EQ(version.major, 65535);
    CHECK_EQ(version.release, 6);
    CHECK(!parse_product_version("65536.0.0.0.0", &version));
    CHECK(!parse_product_version("0.0.0.65536.0", &version));
    CHECK(!parse_product_version("0.0.0.0.65536", &version));

    uint16_t lines[2] = {0, 0};
    CHECK(parse_rdd6_lines("9,572", lines));
    CHECK_EQ(lines[0], 9);
    CHECK_EQ(lines[1], 572);
    CHECK(parse_rdd6_lines("65535", lines));
    CHECK_EQ(lines[0], 65535);
    CHECK_EQ(lines[1], 65535);
    CHECK(!parse_rdd6_lines("65536", lines));
    CHECK(!parse_rdd6_lines("9,65536", lines));
    CHECK(!parse_rdd6_lines("65536,9", lines));

    uint8_t field_num = 0;
    CHECK(parse_field_dominance("2", &field_num));
    CHECK_EQ(field_num, 2);
    CHECK(!parse_field_dominance("3", &field_num));

    mxfThreeColorPrimaries primaries;
    CHECK(parse_three_color_primaries("1,2,3,4,5,65535", &primaries));
    CHECK_EQ(primaries.primaries[2].y, 65535);
    CHECK(!parse_three_color_primaries("1,2,3,4,5,65536", &primaries));
    CHECK(!parse_three_color_primaries("65536,2,3,4,5,6", &primaries));

    mxfColorPrimary primary;
    CHECK(parse_color_primary("65535,1", &primary));
    CHECK_EQ(primary.x, 65535);
    CHECK_EQ(primary.y, 1);
    CHECK(!parse_color_primary("65536,1", &primary));
    CHECK(!parse_color_primary("1,65536", &primary));
}

static void test_app_utils_filename_pattern()
{
    // pattern variable names are matched case insensitively, also with bytes >= 0x80 in the pattern
    map<EssenceType, string> names;
    names[get_generic_essence_type(AVCI100_1080I)] = "avci";
    CHECK_EQ(create_filename_from_pattern("out_{type}.mxf", AVCI100_1080I, names, g_Null_UMID, g_Null_UMID),
             "out_avci.mxf");
    CHECK_EQ(create_filename_from_pattern("out_{TYPE}.mxf", AVCI100_1080I, names, g_Null_UMID, g_Null_UMID),
             "out_AVCI.mxf");
    CHECK_EQ(create_filename_from_pattern("\xC9_{tYpE}_{\xC9}.mxf", AVCI100_1080I, names, g_Null_UMID, g_Null_UMID),
             "\xC9_avci_{\xC9}.mxf");

    // A partial name longer than the variable it is compared with must not be compared past the end of
    // the variable literal. Comparing past the end gives the same result, because the literal's
    // terminating zero byte never matches a pattern character, so these checks only detect a
    // regression when the test runs with AddressSanitizer, which reports the out of bounds read.
    CHECK_EQ(create_filename_from_pattern("out_{typex_longer}.mxf", AVCI100_1080I, names, g_Null_UMID, g_Null_UMID),
             "out_{typex_longer}.mxf");
    CHECK_EQ(create_filename_from_pattern("out_{fp_umid_and_more", AVCI100_1080I, names, g_Null_UMID, g_Null_UMID),
             "out_{fp_umid_and_more");
    // "{mp_uuid" is compared with the shorter "{type}" before "{mp_uuid}" matches
    CHECK_THROWS(create_filename_from_pattern("out_{mp_uuid}.mxf", AVCI100_1080I, names, g_Null_UMID,
                                              g_Null_UMID));
}

static void test_app_utils_avci_stop_bit()
{
    // AVC-Intra header: a single differing bit is the stop bit
    unsigned char input_data[AVCI_HEADER_SIZE];
    unsigned char ps_data[AVCI_HEADER_SIZE];
    memset(input_data, 0, sizeof(input_data));
    memset(ps_data, 0, sizeof(ps_data));
    ps_data[100] = 0x80;
    // padding followed by a PPS NAL unit after the stop bit
    input_data[200] = ps_data[200] = 0x01;
    input_data[201] = ps_data[201] = 0x68;
    bool missing_stop_bit = false;
    bool other_differences = true;
    check_avid_avci_stop_bit(input_data, ps_data, sizeof(input_data), &missing_stop_bit, &other_differences);
    CHECK(missing_stop_bit);
    CHECK(!other_differences);
    input_data[0] = 0x01;
    check_avid_avci_stop_bit(input_data, ps_data, sizeof(input_data), &missing_stop_bit, &other_differences);
    CHECK(other_differences);
}

static void test_app_utils_progress()
{
    // the progress is printed to stdout when it reaches the next update value
    StdoutCapture capture("print_progress_stdout.txt");
    float next_update;
    init_progress(&next_update);
    print_progress(0, 10, &next_update);    // prints 0.0%
    float after_start = next_update;
    print_progress(5, 10, &next_update);    // prints 50.0%
    float after_half = next_update;
    print_progress(5, 10, &next_update);    // below the next update value: nothing
    print_progress(3, 0, &next_update);     // no duration: nothing
    string output = capture.Stop();

    CHECK_EQ(output, "  0.0%\r  50.0%\r");
    CHECK_MSG(after_start > 0.0f && after_start < 0.2f, value_text(after_start));
    CHECK_MSG(after_half > 50.0f && after_half < 50.2f, value_text(after_half));
    CHECK_MSG(next_update == after_half, value_text(next_update));
}

static void test_app_utils_rt_sleep()
{
    CHECK_EQ(delta_tick_count(5, 3), 0);
    CHECK_EQ(delta_tick_count(3, 5), 2);

    // 50 samples at 1000 Hz in real time: rt_sleep returns 50 ms after the start tick. The tick count
    // may be a coarse clock, so a smaller elapsed time is accepted.
    Rational rate_1000 = {1000, 1};
    uint64_t start_tick = get_tick_count();
    CHECK(start_tick > 0);
    rt_sleep(1.0f, start_tick, rate_1000, 50);
    uint64_t elapsed = delta_tick_count(start_tick, get_tick_count());
    CHECK_MSG(elapsed >= 40, value_text(elapsed) + " ms");
}

static void test_chna_text_file()
{
    string filename = work_path("chna_track_index_max.txt");
    write_text_file(filename, "track_index: 65535\nuid: ATU_00000001\ntrack_ref: AT_00031001_01\npack_ref: AP_00031001\n");
    WaveCHNA *chna = 0;
    CHECK_NO_THROW(chna = parse_chna_text_file(filename));
    CHECK(chna != 0);
    if (chna) {
        CHECK_EQ(chna->GetAudioIDs().size(), 1);
        if (chna->GetAudioIDs().size() == 1)
            CHECK_EQ(chna->GetAudioIDs()[0].track_index, 65535);
    }
    delete chna;
    chna = 0;

    filename = work_path("chna_track_index_too_big.txt");
    write_text_file(filename, "track_index: 65536\nuid: ATU_00000001\ntrack_ref: AT_00031001_01\npack_ref: AP_00031001\n");
    CHECK_THROWS(chna = parse_chna_text_file(filename));
    delete chna;
}

static void test_as11_segmentation()
{
    Rational rate_25 = {25, 1};
    struct
    {
        const char *contents;
        bool valid;
    } seg_tests[] = {
        {"1/2 09:58:00:12 00:00:00:05\n2/2 09:58:00:19 D00:00:00:03\n", true},
        {"1/1 09:58:00:12 E09:58:00:17\n", true},
        {"1/1 09:58:00:12 X\n", true},
        {"65535/65535 09:58:00:12 X\n", true},
        {"65536/1 09:58:00:12 X\n", false},
        {"1/65536 09:58:00:12 X\n", false},
        {"-1/1 09:58:00:12 X\n", false},
        {"1/-1 09:58:00:12 X\n", false},
        {"1/1 32768:58:00:12 X\n", false},
        {"1/1 -9:58:00:12 X\n", false},
        {"1/1 09:58:00:12 E32768:58:00:17\n", false},
        {"1/1 09:58:00:12 E09:58:-1:17\n", false},
        {"1/1 09:58:00:12 D00:00:00:32768\n", false},
        {"1/1 09:58:00:12 D00:-1:00:00\n", false},
        {"1/1 09:58:00:12 E09:58:00:12\n", false},  // zero duration
        {"1/1 09:58:00:12 Y\n", false},             // neither an end, a duration nor the last marker
        {"segment\n", false},
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(seg_tests); i++) {
        string filename = work_path("as11_segmentation.txt");
        write_text_file(filename, seg_tests[i].contents);
        AS11Helper helper;
        bool result = helper.ParseSegmentationFile(filename.c_str(), rate_25);
        CHECK_MSG(result == seg_tests[i].valid, string("segmentation file '") + seg_tests[i].contents + "'");
    }
}

static void test_timed_text_manifest()
{
    Rational rate_25 = {25, 1};
    Timecode start_tc(rate_25, false, 10, 0, 0, 0);
    struct
    {
        const char *start;
        bool valid;
    } start_tests[] = {
        {"10:00:01:00", true},
        {"10:00:01;00", true},
        {"25", true},
        {"-1:00:00:00", false},
        {"10:00:40000:00", false},
        {"10:00:00:00x", true},
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(start_tests); i++) {
        string filename = work_path("tt_manifest.txt");
        write_text_file(filename, string("file: text.xml\nprofile: imsc1/text\nencoding: UTF-8\nstart: ") + start_tests[i].start + "\n");
        TimedTextManifestParser parser;
        bool result = parser.Parse(filename, start_tc, rate_25);
        CHECK_MSG(result == start_tests[i].valid, string("manifest start '") + start_tests[i].start + "'");
    }
}


void unit_test::get_apps_tests(vector<TestCase> *tests)
{
    const TestCase cases[] = {
        UNIT_TEST_CASE(test_app_utils_frame_rate_and_timecode),
        UNIT_TEST_CASE(test_app_utils_partition_interval),
        UNIT_TEST_CASE(test_app_utils_parse_values),
        UNIT_TEST_CASE(test_app_utils_filename_pattern),
        UNIT_TEST_CASE(test_app_utils_avci_stop_bit),
        UNIT_TEST_CASE(test_app_utils_progress),
        UNIT_TEST_CASE(test_app_utils_rt_sleep),
        UNIT_TEST_CASE(test_chna_text_file),
        UNIT_TEST_CASE(test_as11_segmentation),
        UNIT_TEST_CASE(test_timed_text_manifest),
    };
    tests->insert(tests->end(), cases, cases + BMX_ARRAY_SIZE(cases));
}
