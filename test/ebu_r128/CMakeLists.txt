# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

find_package(Python3 COMPONENTS Interpreter)
if(Python3_Interpreter_FOUND)
    file(MAKE_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}/work)
    add_test(NAME bmx_ebu_r128
        COMMAND ${CMAKE_COMMAND}
            -D PYTHON3=${Python3_EXECUTABLE}
            -D BMXLOUDNESS=$<TARGET_FILE:bmxloudness>
            -D TEST_SOURCE_DIR=${CMAKE_CURRENT_SOURCE_DIR}
            -P ${CMAKE_CURRENT_SOURCE_DIR}/test_r128.cmake
        WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}/work
    )
    add_test(NAME bmx_ebu_r128_mxf
        COMMAND ${Python3_EXECUTABLE} "${CMAKE_CURRENT_SOURCE_DIR}/test_mxf_loudness.py"
            $<TARGET_FILE:raw2bmx>
            "${PROJECT_SOURCE_DIR}/tools/smpte_check/mxf_smpte_check.py"
            $<TARGET_FILE:bmxloudness>
            "${CMAKE_CURRENT_BINARY_DIR}/mxf"
    )
else()
    message("-- WARNING: Skipped bmx_ebu_r128 and bmx_ebu_r128_mxf: no Python 3 interpreter found")
endif()
