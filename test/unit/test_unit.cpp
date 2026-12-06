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

// Unit tests for the bmx library and the app helpers that are part of it. The tests are in the
// test_<group>.cpp files and the check helpers in unit_test.h.
//
// Usage: bmx_unit_tests <test data directory> <work directory> [<group>...]
// The groups are common, essence_parser, mxf_helper, wave_sound, writer_helper and apps. All groups
// are run if none is given. The exit status is non-zero if a check failed.

#include <cstdio>
#include <cstring>
#include <exception>

#include "unit_test.h"

using namespace std;
using namespace unit_test;


struct TestGroup
{
    const char *name;
    void (*get_tests)(vector<TestCase> *tests);
};

static const TestGroup TEST_GROUPS[] =
{
    {"common",          get_common_tests},
    {"essence_parser",  get_essence_parser_tests},
    {"mxf_helper",      get_mxf_helper_tests},
    {"wave_sound",      get_wave_sound_tests},
    {"writer_helper",   get_writer_helper_tests},
    {"apps",            get_apps_tests},
};

static const size_t NUM_TEST_GROUPS = sizeof(TEST_GROUPS) / sizeof(TEST_GROUPS[0]);


// Runs a test case and returns false if a check failed or an exception was not caught
static bool run_test(const TestCase &test)
{
    int failures_before = g_num_failures;
    try
    {
        test.function();
    }
    catch (const std::exception &ex)
    {
        fprintf(stderr, "%s: unexpected exception: %s\n", test.name, ex.what());
        g_num_failures++;
    }
    catch (...)
    {
        fprintf(stderr, "%s: unexpected exception\n", test.name);
        g_num_failures++;
    }
    return g_num_failures == failures_before;
}

static void print_usage(const char *cmd)
{
    fprintf(stderr, "Usage: %s <test data directory> <work directory> [<group>...]\n", cmd);
    fprintf(stderr, "Groups:");
    size_t i;
    for (i = 0; i < NUM_TEST_GROUPS; i++)
        fprintf(stderr, " %s", TEST_GROUPS[i].name);
    fprintf(stderr, "\n");
}

int main(int argc, const char **argv)
{
    if (argc < 3) {
        print_usage(argv[0]);
        return 1;
    }
    set_directories(argv[1], argv[2]);

    vector<const TestGroup*> groups;
    int i;
    for (i = 3; i < argc; i++) {
        size_t g;
        for (g = 0; g < NUM_TEST_GROUPS; g++) {
            if (strcmp(argv[i], TEST_GROUPS[g].name) == 0)
                break;
        }
        if (g == NUM_TEST_GROUPS) {
            fprintf(stderr, "Unknown test group '%s'\n", argv[i]);
            print_usage(argv[0]);
            return 1;
        }
        groups.push_back(&TEST_GROUPS[g]);
    }
    if (groups.empty()) {
        size_t g;
        for (g = 0; g < NUM_TEST_GROUPS; g++)
            groups.push_back(&TEST_GROUPS[g]);
    }

    int num_tests = 0;
    int num_failed_tests = 0;
    size_t g;
    for (g = 0; g < groups.size(); g++) {
        vector<TestCase> tests;
        groups[g]->get_tests(&tests);
        size_t t;
        for (t = 0; t < tests.size(); t++) {
            num_tests++;
            if (!run_test(tests[t])) {
                num_failed_tests++;
                fprintf(stderr, "FAILED: %s/%s\n", groups[g]->name, tests[t].name);
            }
        }
    }

    printf("%d tests, %d checks, %d failed tests, %d failures\n", num_tests, g_num_checks, num_failed_tests,
           g_num_failures);
    return g_num_failures == 0 ? 0 : 1;
}
