# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# Needs Clang, and the libraries built with -fsanitize=fuzzer-no-link (see .github/workflows/fuzz.yml)
if(NOT CMAKE_CXX_COMPILER_ID MATCHES "Clang")
    message(FATAL_ERROR "BMX_BUILD_FUZZERS needs Clang")
endif()

add_executable(fuzz_mxf_reader
    fuzz_mxf_reader.cpp
)
target_link_libraries(fuzz_mxf_reader bmx -fsanitize=fuzzer)
