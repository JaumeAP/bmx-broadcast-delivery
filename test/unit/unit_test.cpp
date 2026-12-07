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

// The check, file and stdout capture helpers of the bmx unit tests

#include <cstdio>
#include <cstring>

#if defined(_WIN32)
#include <io.h>
#define dup _dup
#define dup2 _dup2
#define fileno _fileno
#define close _close
#else
#include <unistd.h>
#endif

#include "unit_test.h"

using namespace std;

namespace unit_test
{

int g_num_checks = 0;
int g_num_failures = 0;

static string g_data_dir;
static string g_work_dir;

void check_failed(const char *file, int line, const string &message)
{
    g_num_failures++;
    fprintf(stderr, "%s:%d: CHECK FAILED: %s\n", file, line, message.c_str());
}

void check_msg(bool cond, const char *cond_str, const string &message, const char *file, int line)
{
    g_num_checks++;
    if (!cond) {
        if (message.empty())
            check_failed(file, line, cond_str);
        else
            check_failed(file, line, string(cond_str) + ": " + message);
    }
}

string value_text(const string &value)
{
    return "\"" + value + "\"";
}

string value_text(const char *value)
{
    return value ? value_text(string(value)) : string("(null)");
}

string value_text(char value)
{
    return value_text((int)value);
}

string value_text(signed char value)
{
    return value_text((int)value);
}

string value_text(unsigned char value)
{
    return value_text((unsigned int)value);
}

string value_text(bool value)
{
    return value ? "true" : "false";
}

string value_text(const bmx::Rational &value)
{
    return value_text(value.numerator) + "/" + value_text(value.denominator);
}

void set_directories(const string &data_dir, const string &work_dir)
{
    g_data_dir = data_dir;
    g_work_dir = work_dir;
}

string data_path(const string &name)
{
    return g_data_dir + "/" + name;
}

string work_path(const string &name)
{
    return g_work_dir + "/" + name;
}

void write_text_file(const string &filename, const string &contents)
{
    write_binary_file(filename, vector<unsigned char>(contents.begin(), contents.end()));
}

void write_binary_file(const string &filename, const vector<unsigned char> &contents)
{
    FILE *file = fopen(filename.c_str(), "wb");
    if (!file) {
        fprintf(stderr, "Failed to open '%s' for writing\n", filename.c_str());
        throw false;
    }
    bool ok = contents.empty() || fwrite(&contents[0], 1, contents.size(), file) == contents.size();
    if (fclose(file) != 0)
        ok = false;
    if (!ok) {
        fprintf(stderr, "Failed to write '%s'\n", filename.c_str());
        throw false;
    }
}

vector<unsigned char> read_binary_file(const string &filename)
{
    vector<unsigned char> contents;
    FILE *file = fopen(filename.c_str(), "rb");
    if (!file) {
        fprintf(stderr, "Failed to open '%s' for reading\n", filename.c_str());
        throw false;
    }
    unsigned char buffer[4096];
    size_t num_read;
    do {
        num_read = fread(buffer, 1, sizeof(buffer), file);
        contents.insert(contents.end(), buffer, buffer + num_read);
    } while (num_read == sizeof(buffer)); // a short read means end of file or an error
    bool read_error = ferror(file) != 0;
    fclose(file);
    if (read_error) {
        fprintf(stderr, "Failed to read '%s'\n", filename.c_str());
        throw false;
    }
    return contents;
}

string read_text_file(const string &filename)
{
    vector<unsigned char> contents = read_binary_file(filename);
    return string(contents.begin(), contents.end());
}

void append_u16_le(vector<unsigned char> *data, uint16_t value)
{
    data->push_back((unsigned char)(value & 0xff));
    data->push_back((unsigned char)(value >> 8));
}

void append_u32_le(vector<unsigned char> *data, uint32_t value)
{
    for (int i = 0; i < 4; i++)
        data->push_back((unsigned char)((value >> (8 * i)) & 0xff));
}

void append_u64_le(vector<unsigned char> *data, uint64_t value)
{
    for (int i = 0; i < 8; i++)
        data->push_back((unsigned char)((value >> (8 * i)) & 0xff));
}

void append_u16_be(vector<unsigned char> *data, uint16_t value)
{
    data->push_back((unsigned char)(value >> 8));
    data->push_back((unsigned char)(value & 0xff));
}

void append_u32_be(vector<unsigned char> *data, uint32_t value)
{
    for (int i = 3; i >= 0; i--)
        data->push_back((unsigned char)((value >> (8 * i)) & 0xff));
}

void append_str(vector<unsigned char> *data, const char *str, size_t size)
{
    size_t len = strlen(str);
    for (size_t i = 0; i < size; i++)
        data->push_back(i < len ? (unsigned char)str[i] : 0);
}

const JXSTestFile JXS_TEST_FILES[2] = {
    {"jpegxs/Blender_Sequence_FullHD_1920x1080_8b_422_00000.jxs", 2, 1},
    {"jpegxs/Blender_Sequence_FullHD_1920x1080_8b_444_0000.jxs", 1, 1},
};

size_t find_jxs_marker(const vector<unsigned char> &data, unsigned char marker)
{
    size_t i;
    for (i = 0; i + 1 < data.size(); i++) {
        if (data[i] == 0xff && data[i + 1] == marker)
            return i;
    }
    return JXS_NO_MARKER;
}

StdoutCapture::StdoutCapture(const string &name)
{
    mFilename = work_path(name);
    FILE *file = fopen(mFilename.c_str(), "wb");
    if (!file) {
        fprintf(stderr, "Failed to open '%s' for writing\n", mFilename.c_str());
        throw false;
    }
    fflush(stdout);
    mSavedFd = dup(fileno(stdout));
    bool redirected = mSavedFd >= 0 && dup2(fileno(file), fileno(stdout)) >= 0;
    fclose(file);
    if (!redirected) {
        if (mSavedFd >= 0)
            close(mSavedFd);
        mSavedFd = -1;
        fprintf(stderr, "Failed to redirect stdout to '%s'\n", mFilename.c_str());
        throw false;
    }
}

StdoutCapture::~StdoutCapture()
{
    if (mSavedFd >= 0) {
        fflush(stdout);
        dup2(mSavedFd, fileno(stdout));
        close(mSavedFd);
    }
}

string StdoutCapture::Stop()
{
    if (mSavedFd >= 0) {
        fflush(stdout);
        dup2(mSavedFd, fileno(stdout));
        close(mSavedFd);
        mSavedFd = -1;
    }
    return read_text_file(mFilename);
}

} // namespace unit_test
