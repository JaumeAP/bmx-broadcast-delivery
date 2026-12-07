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

// A small self-contained check helper for the bmx unit tests. Every failed check is printed and the
// test group fails if any check failed.

#ifndef BMX_UNIT_TEST_H_
#define BMX_UNIT_TEST_H_

#include <cstdio>
#include <cstddef>

#include <sstream>
#include <string>
#include <vector>

#include <bmx/BMXTypes.h>

namespace unit_test
{

// The number of checks and of failed checks
extern int g_num_checks;
extern int g_num_failures;

void check_failed(const char *file, int line, const std::string &message);

// Text for a value in a check failure message. Character sized integers are printed as numbers.
template <class T> std::string value_text(const T &value)
{
    std::ostringstream text;
    text << value;
    return text.str();
}
std::string value_text(const std::string &value);
std::string value_text(const char *value);
std::string value_text(char value);
std::string value_text(signed char value);
std::string value_text(unsigned char value);
std::string value_text(bool value);
std::string value_text(const bmx::Rational &value);

// Checks actual == expected. The expected value is converted to the type of the actual value, so a
// literal can be given for any integer type without a sign conversion warning.
template <class A, class E>
void check_eq(const A &actual, const E &expected, const char *actual_str, const char *expected_str, const char *file,
              int line)
{
    g_num_checks++;
    const A expected_value = static_cast<A>(expected);
    if (!(actual == expected_value)) {
        check_failed(file, line,
                     std::string("CHECK_EQ(") + actual_str + ", " + expected_str + "): actual " + value_text(actual) +
                         ", expected " + value_text(expected_value));
    }
}

void check_msg(bool cond, const char *cond_str, const std::string &message, const char *file, int line);

// The test data directory, passed as the first argument, and the work directory for the files the
// tests write, passed as the second argument
void set_directories(const std::string &data_dir, const std::string &work_dir);
std::string data_path(const std::string &name);
std::string work_path(const std::string &name);

void write_text_file(const std::string &filename, const std::string &contents);
void write_binary_file(const std::string &filename, const std::vector<unsigned char> &contents);
std::vector<unsigned char> read_binary_file(const std::string &filename);
std::string read_text_file(const std::string &filename);

// Little and big endian values and fixed size strings padded with zero bytes
void append_u16_le(std::vector<unsigned char> *data, uint16_t value);
void append_u32_le(std::vector<unsigned char> *data, uint32_t value);
void append_u64_le(std::vector<unsigned char> *data, uint64_t value);
void append_u16_be(std::vector<unsigned char> *data, uint16_t value);
void append_u32_be(std::vector<unsigned char> *data, uint32_t value);
void append_str(std::vector<unsigned char> *data, const char *str, size_t size);

// The JPEG XS test files in the test data directory and the subsampling given by their component
// tables
struct JXSTestFile
{
    const char *name;
    uint32_t horizontal_subsampling;
    uint32_t vertical_subsampling;
};
extern const JXSTestFile JXS_TEST_FILES[2];

static const unsigned char JXS_PIH_MARKER = 0x12;
static const unsigned char JXS_CDT_MARKER = 0x13;
static const size_t JXS_NO_MARKER = (size_t)(-1);

// Returns the offset of the 0xff <marker> code, or JXS_NO_MARKER
size_t find_jxs_marker(const std::vector<unsigned char> &data, unsigned char marker);

// Redirects stdout to a file in the work directory until Stop() is called or the object is destroyed
class StdoutCapture
{
public:
    explicit StdoutCapture(const std::string &name);
    ~StdoutCapture();

    // Restores stdout and returns the text written while it was captured
    std::string Stop();

private:
    std::string mFilename;
    int mSavedFd;
};

typedef void (*TestFunction)();

struct TestCase
{
    const char *name;
    TestFunction function;
};

// The test cases of each group, in test_<group>.cpp
void get_common_tests(std::vector<TestCase> *tests);
void get_essence_parser_tests(std::vector<TestCase> *tests);
void get_mxf_helper_tests(std::vector<TestCase> *tests);
void get_wave_sound_tests(std::vector<TestCase> *tests);
void get_writer_helper_tests(std::vector<TestCase> *tests);
void get_apps_tests(std::vector<TestCase> *tests);

} // namespace unit_test

#define CHECK(cond) unit_test::check_msg((cond), #cond, std::string(), __FILE__, __LINE__)

// The message is printed if the check fails, e.g. the loop values the check failed for
#define CHECK_MSG(cond, message) unit_test::check_msg((cond), #cond, (message), __FILE__, __LINE__)

// Prints the actual and expected values if the check fails
#define CHECK_EQ(actual, expected) unit_test::check_eq((actual), (expected), #actual, #expected, __FILE__, __LINE__)

#define CHECK_THROWS(stmt)                                                                                             \
    do {                                                                                                               \
        unit_test::g_num_checks++;                                                                                     \
        bool thrown_ = false;                                                                                          \
        try {                                                                                                          \
            stmt;                                                                                                      \
        } catch (...) {                                                                                                \
            thrown_ = true;                                                                                            \
        }                                                                                                              \
        if (!thrown_)                                                                                                  \
            unit_test::check_failed(__FILE__, __LINE__, std::string("no exception from: ") + #stmt);                   \
    } while (0)

#define CHECK_NO_THROW(stmt)                                                                                           \
    do {                                                                                                               \
        unit_test::g_num_checks++;                                                                                     \
        try {                                                                                                          \
            stmt;                                                                                                      \
        } catch (const std::exception &ex_) {                                                                          \
            unit_test::check_failed(__FILE__, __LINE__, std::string("exception '") + ex_.what() + "' from: " + #stmt); \
        } catch (...) {                                                                                                \
            unit_test::check_failed(__FILE__, __LINE__, std::string("exception from: ") + #stmt);                      \
        }                                                                                                              \
    } while (0)

#define UNIT_TEST_CASE(function)                                                                                       \
    {                                                                                                                  \
        #function, function                                                                                            \
    }

#endif
