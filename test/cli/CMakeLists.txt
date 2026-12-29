# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

include("${CMAKE_CURRENT_SOURCE_DIR}/../testing.cmake")

# Writes the binary inputs of the command line tests
add_executable(create_test_fixture
    create_test_fixture.cpp
)

setup_test_dir("cli")

list(APPEND common_args
    -D CREATE_TEST_FIXTURE=$<TARGET_FILE:create_test_fixture>
)

set(tests
    raw2bmx_options
    raw2bmx_input_options
    raw2bmx_essence_detect
    raw2bmx_embed_xml
    bmxtranswrap_options
    as11_dm_files
    mxf2raw_outputs
)

foreach(test ${tests})
    set(args
        "${common_args}"
    )
    # the BBC Archive Preservation file writer is only built with the libMXF archive library
    if(test STREQUAL "mxf2raw_outputs" AND TARGET test_write_archive_mxf)
        list(APPEND args -D TEST_WRITE_ARCHIVE_MXF=$<TARGET_FILE:test_write_archive_mxf>)
    endif()
    list(APPEND args
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_${test}.cmake"
    )
    setup_test("cli" "bmx_cli_${test}" "${args}")
endforeach()

# The SMPTE ST 377-1 file structure check needs a Python 3 interpreter
find_package(Python3 COMPONENTS Interpreter)
if(Python3_Interpreter_FOUND)
    set(args
        "${common_args}"
        -D PYTHON3=${Python3_EXECUTABLE}
        -D SMPTE_CHECK=${PROJECT_SOURCE_DIR}/tools/smpte_check/mxf_smpte_check.py
        -D SMPTE_MUTANTS=${CMAKE_CURRENT_SOURCE_DIR}/smpte_check_mutants.py
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_smpte_conformance.cmake"
    )
    setup_test("cli" "bmx_cli_smpte_conformance" "${args}")

    # smpte_check_coverage.py also reads the files that these tests write: they run first, also with ctest -R
    set(sample_tests
        bmx_cli_raw2bmx_options
        bmx_cli_raw2bmx_input_options
        bmx_cli_raw2bmx_embed_xml
        bmx_cli_mxf2raw_outputs
    )
    set_tests_properties(${sample_tests} PROPERTIES FIXTURES_SETUP "smpte_check_samples")
    set_property(TEST bmx_cli_smpte_conformance APPEND PROPERTY FIXTURES_REQUIRED "smpte_check_samples")
    # Over 30 s: ctest -LE slow leaves it out
    set_property(TEST bmx_cli_smpte_conformance APPEND PROPERTY LABELS slow)

    # The delivery script and the broadcaster JSON files repeat values of the shared profile table
    add_test(NAME bmx_cli_delivery_profiles
        COMMAND ${Python3_EXECUTABLE} "${CMAKE_CURRENT_SOURCE_DIR}/delivery_profiles_unit.py"
            "${PROJECT_SOURCE_DIR}/meta/dolby_e_delivery"
    )

    # The delivery script is a POSIX shell script
    if(UNIX)
        add_test(NAME bmx_cli_rtve_delivery
            COMMAND ${Python3_EXECUTABLE} "${CMAKE_CURRENT_SOURCE_DIR}/smpte_rtve_delivery.py"
                $<TARGET_FILE:create_test_essence>
                $<TARGET_FILE:raw2bmx>
                "${PROJECT_SOURCE_DIR}/meta/dolby_e_delivery/dolby_e_delivery.sh"
                "${PROJECT_SOURCE_DIR}/tools/smpte_check/mxf_smpte_check.py"
                "${CMAKE_CURRENT_SOURCE_DIR}/../aes3_non_audio/avc_longgop_2160p50.h264"
                "${CMAKE_CURRENT_BINARY_DIR}/rtve_delivery"
        )
    endif()

    # The malformed files are written by malform_mxf.py
    set(args
        "${common_args}"
        -D PYTHON3=${Python3_EXECUTABLE}
        -D SMPTE_CHECK_DIR=${PROJECT_SOURCE_DIR}/tools/smpte_check
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_malformed_mxf.cmake"
    )
    setup_test("cli" "bmx_cli_malformed_mxf" "${args}")

    # The IAB input is written by create_test_iab.py
    set(args
        "${common_args}"
        -D PYTHON3=${Python3_EXECUTABLE}
        -D SMPTE_CHECK=${PROJECT_SOURCE_DIR}/tools/smpte_check/mxf_smpte_check.py
    )
    if(BMX_BUILD_TOOLS)
        list(APPEND args -D BMXPARSE=$<TARGET_FILE:bmxparse>)
    endif()
    list(APPEND args
        -D CREATE_TEST_ESSENCE=$<TARGET_FILE:create_test_essence>
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_raw2bmx_iab.cmake"
    )
    setup_test("cli" "bmx_cli_raw2bmx_iab" "${args}")
else()
    message("-- WARNING: Skipped bmx_cli_smpte_conformance, bmx_cli_malformed_mxf and bmx_cli_raw2bmx_iab: no Python 3 interpreter found")
endif()

if(BMX_BUILD_TOOLS)
    set(args
        "${common_args}"
        -D BMXPARSE=$<TARGET_FILE:bmxparse>
        -D H264DUMP=$<TARGET_FILE:h264dump>
        -D J2CDUMP=$<TARGET_FILE:j2cdump>
        -D JP2EXTRACT=$<TARGET_FILE:jp2extract>
        -D RDD36DUMP=$<TARGET_FILE:rdd36dump>
        -D MOVDUMP=$<TARGET_FILE:movdump>
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_tools.cmake"
    )
    setup_test("cli" "bmx_cli_tools" "${args}")
endif()
