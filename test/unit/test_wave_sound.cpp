/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

// Unit tests of the Wave reader and the sound conversion functions

#include <cstring>

#include <libMXF++/MXF.h>

#include <bmx/BMXException.h>
#include <bmx/Utils.h>
#include <bmx/essence_parser/SoundConversion.h>
#include <bmx/wave/WaveBEXT.h>
#include <bmx/wave/WaveFileIO.h>
#include <bmx/wave/WaveReader.h>

#include "unit_test.h"

namespace bmx
{
extern bool BMX_REGRESSION_TEST;
}

using namespace std;
using namespace bmx;
using namespace unit_test;

static vector<unsigned char> create_wave_header(bool rf64, uint64_t ds64_data_size)
{
    vector<unsigned char> data;
    append_str(&data, rf64 ? "RF64" : "RIFF", 4);
    append_u32_le(&data, rf64 ? UINT32_MAX : 0);
    append_str(&data, "WAVE", 4);
    if (rf64) {
        append_str(&data, "ds64", 4);
        append_u32_le(&data, 28);
        append_u64_le(&data, 0);              // riff size
        append_u64_le(&data, ds64_data_size); // data size
        append_u64_le(&data, 1);              // sample count
        append_u32_le(&data, 0);              // table length
    }
    append_str(&data, "fmt ", 4);
    append_u32_le(&data, 16);
    append_u16_le(&data, 1); // PCM
    append_u16_le(&data, 1); // channels
    append_u32_le(&data, 48000);
    append_u32_le(&data, 48000 * 2);
    append_u16_le(&data, 2);  // block align
    append_u16_le(&data, 16); // bits per sample
    return data;
}

static void test_wave_bext_date()
{
    // bext chunk with an out of range origination date + time only gives a warning, and the
    // timestamp keeps the value the BEXT constructor set: all zero in regression test mode, instead
    // of the time now
    bool regression_test = BMX_REGRESSION_TEST;
    BMX_REGRESSION_TEST = true;

    const char *dates[2][2] = {{"2026-13-01", "25:00:00"}, {"2026-12-06", "10:20:30"}};
    int i;
    for (i = 0; i < 2; i++) {
        vector<unsigned char> data = create_wave_header(false, 0);
        append_str(&data, "bext", 4);
        append_u32_le(&data, 602);
        append_str(&data, "description", 256);
        append_str(&data, "originator", 32);
        append_str(&data, "reference", 32);
        append_str(&data, dates[i][0], 10);
        append_str(&data, dates[i][1], 8);
        append_u64_le(&data, 0); // time reference
        append_u16_le(&data, 0); // version
        append_str(&data, "", 254);
        append_str(&data, "data", 4);
        append_u32_le(&data, 4);
        append_u32_le(&data, 0);

        string filename = work_path(i == 0 ? "bext_invalid_date.wav" : "bext_valid_date.wav");
        write_binary_file(filename, data);

        WaveReader *reader = 0;
        CHECK_NO_THROW(reader = WaveReader::Open(WaveFileIO::OpenRead(filename), true));
        CHECK(reader && reader->GetBEXT());
        if (reader && reader->GetBEXT()) {
            Timestamp ts = reader->GetBEXT()->GetOriginatorTimestamp();
            if (i == 0) {
                CHECK_EQ(ts.year, 0);
                CHECK_EQ(ts.month, 0);
                CHECK_EQ(ts.day, 0);
                CHECK_EQ(ts.hour, 0);
                CHECK_EQ(ts.min, 0);
                CHECK_EQ(ts.sec, 0);
                CHECK_EQ(ts.qmsec, 0);
            } else {
                CHECK_EQ(ts.year, 2026);
                CHECK_EQ(ts.month, 12);
                CHECK_EQ(ts.day, 6);
                CHECK_EQ(ts.hour, 10);
                CHECK_EQ(ts.min, 20);
                CHECK_EQ(ts.sec, 30);
                CHECK_EQ(ts.qmsec, 0);
            }
        }
        delete reader;
    }

    BMX_REGRESSION_TEST = regression_test;
}

static void test_wave_rf64_data_size()
{
    // RF64 ds64 data size > INT64_MAX is rejected
    uint64_t data_sizes[2] = {UINT64_C(0x8000000000000000), 4};
    int i;
    for (i = 0; i < 2; i++) {
        vector<unsigned char> data = create_wave_header(true, data_sizes[i]);
        append_str(&data, "data", 4);
        append_u32_le(&data, UINT32_MAX);
        append_u32_le(&data, 0);

        string filename = work_path(i == 0 ? "rf64_huge_data.wav" : "rf64_valid_data.wav");
        write_binary_file(filename, data);

        WaveReader *reader = 0;
        if (i == 0) {
            // Open() logs the exception and returns null
            CHECK_NO_THROW(reader = WaveReader::Open(WaveFileIO::OpenRead(filename), true));
            CHECK(reader == 0);
        } else {
            CHECK_NO_THROW(reader = WaveReader::Open(WaveFileIO::OpenRead(filename), true));
            CHECK(reader != 0);
            if (reader)
                CHECK_EQ(reader->GetNumTracks(), 1);
        }
        delete reader;
    }
}

static void test_wave_rf64_chunk_table()
{
    // the ds64 chunk can have a table with the sizes of other chunks, and reserved bytes after it (EBU Tech 3306)
    //   0: table with the size of a "big " chunk, which has the size 0xffffffff in its own header
    //   1: no table, 32 reserved bytes
    //   2: the table is longer than the chunk, which is refused
    //   3: the ds64 chunk is shorter than its fixed fields, which is refused
    int i;
    for (i = 0; i < 4; i++) {
        vector<unsigned char> data;
        append_str(&data, "RF64", 4);
        append_u32_le(&data, UINT32_MAX);
        append_str(&data, "WAVE", 4);
        append_str(&data, "ds64", 4);
        append_u32_le(&data, i == 0 ? 28 + 2 * 12 + 4 : (i == 1 ? 28 + 32 : (i == 2 ? 28 : 24)));
        append_u64_le(&data, 0); // riff size
        append_u64_le(&data, 4); // data size
        append_u64_le(&data, 2); // sample count
        if (i != 3)
            append_u32_le(&data, i == 0 ? 2 : (i == 2 ? 1 : 0)); // table length
        if (i == 0) {
            append_str(&data, "none", 4);
            append_u64_le(&data, UINT64_C(0x100000000));
            append_str(&data, "big ", 4);
            append_u64_le(&data, 6);
            append_u32_le(&data, 0); // reserved
        } else if (i == 1) {
            append_str(&data, "", 32); // reserved
        }
        append_str(&data, "fmt ", 4);
        append_u32_le(&data, 16);
        append_u16_le(&data, 1); // PCM
        append_u16_le(&data, 1); // channels
        append_u32_le(&data, 48000);
        append_u32_le(&data, 48000 * 2);
        append_u16_le(&data, 2);  // block align
        append_u16_le(&data, 16); // bits per sample
        if (i == 0) {
            append_str(&data, "big ", 4);
            append_u32_le(&data, UINT32_MAX);
            append_str(&data, "abcdef", 6);
        }
        append_str(&data, "data", 4);
        append_u32_le(&data, UINT32_MAX);
        append_u32_le(&data, 0x04030201);

        static const char *const names[4] = {"rf64_table.wav", "rf64_reserved.wav", "rf64_long_table.wav",
                                             "rf64_short_ds64.wav"};
        string filename = work_path(names[i]);
        write_binary_file(filename, data);

        WaveReader *reader = 0;
        CHECK_NO_THROW(reader = WaveReader::Open(WaveFileIO::OpenRead(filename), true));
        if (i >= 2) {
            CHECK(reader == 0);
        } else {
            CHECK(reader != 0);
            if (reader) {
                CHECK_EQ(reader->GetNumTracks(), 1);
                CHECK_EQ(reader->GetDuration(), 2);
                CHECK_EQ(reader->GetNumAdditionalChunks(), (uint32_t)(i == 0 ? 1 : 0));
                if (i == 0 && reader->GetNumAdditionalChunks() == 1)
                    CHECK_EQ(reader->GetAdditionalChunk((uint32_t)0)->Size(), 6);
            }
        }
        delete reader;
    }
}

static void test_wave_without_data()
{
    // a file that ends before its data chunk is refused, and nothing that was read from it is kept
    vector<unsigned char> data = create_wave_header(false, 0);
    append_str(&data, "test", 4);
    append_u32_le(&data, 4);
    append_u32_le(&data, 0);

    string filename = work_path("wave_without_data.wav");
    write_binary_file(filename, data);

    WaveReader *reader = 0;
    CHECK_NO_THROW(reader = WaveReader::Open(WaveFileIO::OpenRead(filename), true));
    CHECK(reader == 0);
    delete reader;
}

static void test_wave_without_channels()
{
    // a channel count of 0 is refused, with and without a block align
    size_t i;
    for (i = 0; i < 2; i++) {
        vector<unsigned char> data = create_wave_header(false, 0);
        data[22] = 0; // channels
        if (i == 0)
            data[32] = 0; // block align
        append_str(&data, "data", 4);
        append_u32_le(&data, 4);
        append_u32_le(&data, 0);

        string filename = work_path("wave_without_channels.wav");
        write_binary_file(filename, data);

        WaveReader *reader = 0;
        CHECK_NO_THROW(reader = WaveReader::Open(WaveFileIO::OpenRead(filename), true));
        CHECK(reader == 0);
        delete reader;
    }
}

static void test_sound_interleave()
{
    // 2 channels, 16-bit
    unsigned char interleaved[8] = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08};
    unsigned char output[8];
    memset(output, 0, sizeof(output));
    CHECK_NO_THROW(deinterleave_audio(interleaved, 8, 16, 2, 1, output, sizeof(output)));
    CHECK_EQ(output[0], 0x03);
    CHECK_EQ(output[1], 0x04);
    CHECK_EQ(output[2], 0x07);
    CHECK_EQ(output[3], 0x08);
    CHECK_THROWS(deinterleave_audio(interleaved, 8, 16, 2, 2, output, sizeof(output)));
    CHECK_THROWS(deinterleave_audio(interleaved, 8, 16, 0, 0, output, sizeof(output)));

    unsigned char mono[4] = {0xa1, 0xa2, 0xb1, 0xb2};
    unsigned char stereo[8];
    memset(stereo, 0, sizeof(stereo));
    CHECK_NO_THROW(interleave_audio(mono, 4, 16, 2, 1, stereo, sizeof(stereo)));
    CHECK_EQ(stereo[2], 0xa1);
    CHECK_EQ(stereo[3], 0xa2);
    CHECK_EQ(stereo[6], 0xb1);
    CHECK_EQ(stereo[7], 0xb2);
    CHECK_THROWS(interleave_audio(mono, 4, 16, 2, 2, stereo, sizeof(stereo)));
}

static void test_sound_aes3()
{
    // AES3: 1 sample, 8 channels of 4 bytes. Channel n holds the 24-bit sample 0xn12345 shifted
    // left by 4 bits
    unsigned char aes3[4 + 8 * 4];
    memset(aes3, 0, sizeof(aes3));
    aes3[0] = 0;
    aes3[1] = 1; // sample count lsb
    aes3[2] = 0;
    aes3[3] = 0xff; // channel valid flags
    int c;
    for (c = 0; c < 8; c++) {
        uint32_t value = ((uint32_t)(0x100000 * c) | 0x12345) << 4;
        aes3[4 + 4 * c + 0] = (unsigned char)(value & 0xff);
        aes3[4 + 4 * c + 1] = (unsigned char)((value >> 8) & 0xff);
        aes3[4 + 4 * c + 2] = (unsigned char)((value >> 16) & 0xff);
        aes3[4 + 4 * c + 3] = (unsigned char)((value >> 24) & 0xff);
    }
    CHECK_EQ(get_aes3_sample_count(aes3, sizeof(aes3)), 1);

    unsigned char pcm[3 * 8];
    memset(pcm, 0, sizeof(pcm));
    CHECK_EQ(convert_aes3_to_pcm(aes3, sizeof(aes3), false, 24, 2, pcm, sizeof(pcm)), sizeof(aes3));
    CHECK_EQ(pcm[0], 0x45);
    CHECK_EQ(pcm[1], 0x23);
    CHECK_EQ(pcm[2], 0x21);
    CHECK_EQ(convert_aes3_to_pcm(aes3, sizeof(aes3), true, 16, 3, pcm, sizeof(pcm)), sizeof(aes3));
    CHECK_EQ(pcm[0], 0x23);
    CHECK_EQ(pcm[1], 0x31);
    CHECK_EQ(convert_aes3_to_pcm(aes3, sizeof(aes3), false, 24, 7, pcm, sizeof(pcm)), sizeof(aes3));
    CHECK_EQ(pcm[2], 0x71);

    // the channel number is a uint32_t: 8 and values that wrapped in a smaller type are rejected
    CHECK_THROWS(convert_aes3_to_pcm(aes3, sizeof(aes3), true, 16, 8, pcm, sizeof(pcm)));
    CHECK_THROWS(convert_aes3_to_pcm(aes3, sizeof(aes3), true, 16, 256, pcm, sizeof(pcm)));
    CHECK_THROWS(convert_aes3_to_pcm(aes3, sizeof(aes3), true, 16, 65536, pcm, sizeof(pcm)));
    CHECK_THROWS(convert_aes3_to_pcm(aes3, sizeof(aes3), true, 16, UINT32_MAX, pcm, sizeof(pcm)));

    CHECK_EQ(convert_aes3_to_mc_pcm(aes3, sizeof(aes3), false, 16, 2, pcm, sizeof(pcm)), sizeof(aes3));
    CHECK_EQ(pcm[0], 0x23);
    CHECK_EQ(pcm[1], 0x01);
    CHECK_EQ(pcm[2], 0x23);
    CHECK_EQ(pcm[3], 0x11);
    CHECK_EQ(convert_aes3_to_mc_pcm(aes3, sizeof(aes3), false, 24, 8, pcm, sizeof(pcm)), sizeof(aes3));
    CHECK_EQ(pcm[21], 0x45);
    CHECK_EQ(pcm[22], 0x23);
    CHECK_EQ(pcm[23], 0x71);

    // the channel count is a uint32_t: more than 8 channels are rejected
    CHECK_THROWS(convert_aes3_to_mc_pcm(aes3, sizeof(aes3), false, 16, 9, pcm, sizeof(pcm)));
    CHECK_THROWS(convert_aes3_to_mc_pcm(aes3, sizeof(aes3), false, 16, 65536 + 2, pcm, sizeof(pcm)));
    CHECK_THROWS(convert_aes3_to_mc_pcm(aes3, sizeof(aes3), false, 16, UINT32_MAX, pcm, sizeof(pcm)));
}

void unit_test::get_wave_sound_tests(vector<TestCase> *tests)
{
    const TestCase cases[] = {
        UNIT_TEST_CASE(test_wave_bext_date),
        UNIT_TEST_CASE(test_wave_rf64_data_size),
        UNIT_TEST_CASE(test_wave_rf64_chunk_table),
        UNIT_TEST_CASE(test_wave_without_data),
        UNIT_TEST_CASE(test_wave_without_channels),
        UNIT_TEST_CASE(test_sound_interleave),
        UNIT_TEST_CASE(test_sound_aes3),
    };
    tests->insert(tests->end(), cases, cases + BMX_ARRAY_SIZE(cases));
}
