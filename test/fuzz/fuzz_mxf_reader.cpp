/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

// libFuzzer target: opens the input as an MXF file and reads it

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <unistd.h>

#include <bmx/mxf_reader/MXFFileReader.h>

using namespace bmx;

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
    static const std::string path = "/tmp/fuzz_mxf_reader." + std::to_string(getpid()) + ".mxf";

    FILE *file = fopen(path.c_str(), "wb");
    if (!file || fwrite(data, 1, size, file) != size || fclose(file) != 0) {
        abort();
    }

    // bmx reports a malformed file with an exception or an error result; only crashes and
    // sanitizer reports are findings
    try {
        MXFFileReader reader;
        if (reader.Open(path) == MXFFileReader::MXF_RESULT_SUCCESS) {
            for (int i = 0; i < 100 && reader.Read(1) == 1; i++) {
            }
        }
    } catch (...) {
    }

    return 0;
}
