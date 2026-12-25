/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

// libFuzzer target: a whole application, chosen when it is compiled (FUZZ_MXF2RAW, FUZZ_BMXTRANSWRAP or FUZZ_RAW2BMX).
// The first byte of the input selects the options and the rest is the input file. The main() of the application is
// compiled as app_main().

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <dirent.h>
#include <string>
#include <unistd.h>
#include <vector>

using namespace std;

extern int app_main(int argc, const char **argv);

static string g_dir;

static void clean_dir()
{
    DIR *dir = opendir(g_dir.c_str());
    if (!dir)
        abort();
    while (dirent *entry = readdir(dir)) {
        if (entry->d_name[0] != '.')
            unlink((g_dir + "/" + entry->d_name).c_str());
    }
    closedir(dir);
}

static vector<string> get_args(unsigned int mode, const string &input, const string &output)
{
    vector<string> args(1, "app");
    auto add = [&args](initializer_list<string> values) { args.insert(args.end(), values); };

#if defined(FUZZ_BMXTRANSWRAP)
    static const char *CLIP_TYPES[] = {"op1a", "d10", "imf", "rdd9", "as02", "wave", "avid", "as11op1a"};
    add({"-t", CLIP_TYPES[mode & 7], "-o", output});
    if (mode & 8)
        add({"--dur", "5"});
    if (mode & 16)
        add({"--group"});
    if (mode & 32)
        add({"--clip-wrap"});
    if (mode & 64)
        add({"--rw-intl"});
    add({input});
    if (mode & 16)
        add({input});
#elif defined(FUZZ_MXF2RAW)
    if (mode & 1)
        add({"--info", "--info-format", "xml", "--info-file", output + ".xml"});
    else
        add({"--info", "--track-chksum", "md5", "--file-chksum", "md5"});
    if (mode & 2)
        add({"--ess-out", output});
    if (mode & 4)
        add({"--as11", "--as10"});
    if (mode & 8)
        add({"--rdd6", "0", output + "_rdd6.xml"});
    if (mode & 16)
        add({"--text-out", output + "_text"});
    if (mode & 32)
        add({"--deint"});
    if (mode & 64)
        add({"--avid"});
    if (mode & 128)
        add({"--wave-chunks", "all", output + "_wave"});
    add({input});
#else
    static const char *ESSENCE[] = {"--iab",     "--iab",      "--wave",     "--wave",
                                    "--tt",      "--j2c_cdci", "--jxs_cdci", "--avc",
                                    "--mpeg2lg", "--vc2",      "--vc3",      "--rdd36_422",
                                    "--mjpeg21", "--anc",      "--dv",       "--mpeg2lg_422p_hl_1080i"};
    unsigned int essence = mode & 15;
    bool imf = (essence < 2 ? essence == 1 : (mode & 16) != 0);
    add({"-t", imf ? "imf" : "op1a", "-o", output});
    if (mode & 32)
        add({"-f", "25"});
    if ((mode & 64) || essence == 4)
        add({"--dur", "3"});
    if (mode & 128)
        add({"--track-mca-labels", "as11", input});
    add({ESSENCE[essence], input});
#endif

    return args;
}

// An application leaves its objects to the system when it stops at an error, so a leak here is not a fault
extern "C" const char *__asan_default_options()
{
    return "detect_leaks=0";
}

extern "C" int LLVMFuzzerInitialize(int *, char ***)
{
    char dir_template[] = "/tmp/fuzz_app.XXXXXX";
    if (!mkdtemp(dir_template))
        abort();
    g_dir = dir_template;
    return 0;
}

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
    if (size < 2)
        return 0;

    string input = g_dir + "/in";
    FILE *file = fopen(input.c_str(), "wb");
    if (!file || fwrite(data + 1, 1, size - 1, file) != size - 1 || fclose(file) != 0)
        abort();

    vector<string> args = get_args(data[0], input, g_dir + "/out");
    vector<const char *> argv;
    for (const string &arg : args)
        argv.push_back(arg.c_str());

    // an application reports a malformed file with its exit status; an exception that leaves it is a crash
    app_main((int)argv.size(), &argv[0]);

    clean_dir();
    return 0;
}
