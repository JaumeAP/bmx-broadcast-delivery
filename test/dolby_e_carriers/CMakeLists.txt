# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

include("${CMAKE_CURRENT_SOURCE_DIR}/../testing.cmake")

# Dolby's example Dolby E carriers from the test/frame337 submodule (DolbyLaboratories/frame337, BSD-3-Clause).
set(carriers "${CMAKE_CURRENT_SOURCE_DIR}/../frame337/test/sources/dde_wav")
if(NOT EXISTS "${carriers}/smpte337m_25fps.wav" AND BMX_DOWNLOAD_MISSING AND BMX_BUILD_TESTING
        AND (NOT DEFINED BUILD_TESTING OR BUILD_TESTING) AND EXISTS "${PROJECT_SOURCE_DIR}/.git")
    message("-- Checking out the test/frame337 submodule")
    execute_process(
        COMMAND ${CMAKE_COMMAND} -E env GIT_TERMINAL_PROMPT=0 git submodule update --init test/frame337
        WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
        TIMEOUT 300
    )
endif()
if(NOT EXISTS "${carriers}/smpte337m_25fps.wav")
    message("-- WARNING: Skipped the Dolby E carrier tests: test/frame337 is not checked out (git submodule update --init)")
    return()
endif()

setup_test_dir("dolby_e_carriers")

# name, carrier file, edit rate, word length
set(cases
    "op1a_2398|smpte337m_2398fps.wav|24000/1001|20"
    "op1a_24|smpte337m_24fps.wav|24|20"
    "op1a_25|smpte337m_25fps.wav|25|20"
    "op1a_2997|smpte337m_2997fps.wav|30000/1001|20"
    "op1a_30|smpte337m_30fps.wav|30|20"
    "op1a_16bit|16bit_25fps_pc11.wav|25|16"
    "rdd9_25|smpte337m_25fps.wav|25|20"
    "rdd9_2997|smpte337m_2997fps.wav|30000/1001|20"
)
# The delivery script is a POSIX shell script.
if(UNIX)
    list(APPEND cases
        "delivery_2398|smpte337m_2398fps.wav|24000/1001|20"
        "delivery_25|smpte337m_25fps.wav|25|20"
        "delivery_2997|smpte337m_2997fps.wav|30000/1001|20"
        "delivery_30|smpte337m_30fps.wav|30|20"
    )
endif()

foreach(case ${cases})
    string(REPLACE "|" ";" fields "${case}")
    list(GET fields 0 name)
    list(GET fields 1 carrier)
    list(GET fields 2 rate)
    list(GET fields 3 bits)
    set(args
        "${common_args}"
        -D CARRIER_TEST=${name}
        -D CARRIER=${carriers}/${carrier}
        -D EDIT_RATE=${rate}
        -D WORD_BITS=${bits}
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_dolby_e_carriers.cmake"
    )
    setup_test("dolby_e_carriers" "bmx_dolby_e_carriers_${name}" "${args}")
endforeach()
