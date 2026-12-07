# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# Helpers for the command line tests. Each test runs commands and checks their exit status, and for
# some commands the values that mxf2raw --info reads back from the output file.
#
# A command that crashes, or that a sanitizer reports an error for, fails the test whatever the
# expected exit status: execute_process gives a signal name instead of a number for a crash, and the
# sanitizer report is found in the command's error output.
#
# The tests have no samples or test data modes: the test scripts return early if TEST_MODE is not
# "check".
#
# The binary inputs are written by CREATE_TEST_FIXTURE (create_test_fixture.cpp) in binary mode, not
# by CMake: file(WRITE) and file(APPEND) write text, which changes 0x0a bytes on Windows.

# check_sanitizer_output(<description> <error output>)
function(check_sanitizer_output description error_output)
    if(error_output MATCHES "AddressSanitizer|UndefinedBehaviorSanitizer|LeakSanitizer|runtime error:")
        message(FATAL_ERROR "${description}: sanitizer error:\n${error_output}")
    endif()
endfunction()

# run_cli(<expected> <description> <command> [<args>...])
#   expected: "ok" for exit status 0, "fail" for exit status 1, "clean" for exit status 0 or 1
function(run_cli expected description)
    execute_process(COMMAND ${ARGN}
        OUTPUT_QUIET
        ERROR_VARIABLE error_output
        RESULT_VARIABLE ret
    )

    check_sanitizer_output("${description}" "${error_output}")

    if(expected STREQUAL "ok")
        set(expected_rets 0)
    elseif(expected STREQUAL "fail")
        set(expected_rets 1)
    elseif(expected STREQUAL "clean")
        set(expected_rets 0 1)
    else()
        message(FATAL_ERROR "Unknown expected result '${expected}'")
    endif()

    list(FIND expected_rets "${ret}" index)
    if(index LESS 0)
        message(FATAL_ERROR "${description}: exit status '${ret}', expected '${expected}'\n"
                            "Command: ${ARGN}\n${error_output}")
    endif()
endfunction()

# mxf_info(<output variable> <mxf filename> [<mxf2raw option>...])
#   Sets the output variable to the mxf2raw --info text output for the file. The options are added
#   before the filename, e.g. --as11.
function(mxf_info output_var filename)
    execute_process(COMMAND ${MXF2RAW} --info ${ARGN} ${filename}
        OUTPUT_VARIABLE info
        ERROR_VARIABLE error_output
        RESULT_VARIABLE ret
    )
    check_sanitizer_output("mxf2raw --info ${filename}" "${error_output}")
    if(NOT ret EQUAL 0)
        message(FATAL_ERROR "mxf2raw --info ${ARGN} ${filename}: exit status '${ret}'\n${error_output}")
    endif()
    set(${output_var} "${info}" PARENT_SCOPE)
endfunction()

# get_info_values(<output variable> <mxf2raw info text> <item name>)
#   Sets the output variable to the list of values of the "<item name> : <value>" lines
function(get_info_values output_var info name)
    string(REGEX MATCHALL "\n *${name} *: [^\n]*" lines "\n${info}")
    set(values)
    foreach(line ${lines})
        string(REGEX REPLACE "^\n *${name} *: " "" value "${line}")
        list(APPEND values "${value}")
    endforeach()
    set(${output_var} "${values}" PARENT_SCOPE)
endfunction()

# expect_info_item(<mxf filename> <item name> <value> [<mxf2raw option>...])
#   Checks that one of the "<item name> : <value>" lines in the mxf2raw --info output has the value
function(expect_info_item filename name value)
    mxf_info(info ${filename} ${ARGN})
    get_info_values(values "${info}" ${name})
    list(FIND values "${value}" index)
    if(index LESS 0)
        message(FATAL_ERROR "${filename}: mxf2raw --info item '${name}' is '${values}', expected '${value}'")
    endif()
endfunction()

# expect_no_info_item(<mxf filename> <item name> [<mxf2raw option>...])
#   Checks that the mxf2raw --info output has no "<item name> : <value>" line
function(expect_no_info_item filename name)
    mxf_info(info ${filename} ${ARGN})
    if("\n${info}" MATCHES "\n *${name} *:")
        get_info_values(values "${info}" ${name})
        message(FATAL_ERROR "${filename}: mxf2raw --info has item '${name}' '${values}', expected none")
    endif()
endfunction()

# expect_essence_type(<mxf filename> <essence type>)
#   Checks that a track in the file has the essence type, as named in the mxf2raw --info output
function(expect_essence_type filename type)
    expect_info_item(${filename} essence_type ${type})
endfunction()

# create_fixture(<type> <filename> [<parameter>...])
#   Writes a binary input file with CREATE_TEST_FIXTURE
function(create_fixture type filename)
    run_cli(ok "create test fixture ${type}" ${CREATE_TEST_FIXTURE} ${type} ${filename} ${ARGN})
endfunction()

# mpeg2_frames(<filename> <width> <height> <frame rate code> <bit rate> <profile and level> <progressive>)
#   Writes 3 MPEG-2 frames with the headers the parsers read: a sequence header, sequence extension,
#   sequence display extension with a colour description, GOP header, I picture header and a slice
#   start code. The slices have no valid picture data.
function(mpeg2_frames filename width height frame_rate_code bit_rate profile_level progressive)
    create_fixture(mpeg2 ${filename} ${width} ${height} ${frame_rate_code} ${bit_rate} ${profile_level}
                   ${progressive})
endfunction()

# create_essence(<type> <duration> <filename>)
function(create_essence type duration filename)
    run_cli(ok "create test essence type ${type}" ${CREATE_TEST_ESSENCE} -t ${type} -d ${duration} ${filename})
endfunction()
