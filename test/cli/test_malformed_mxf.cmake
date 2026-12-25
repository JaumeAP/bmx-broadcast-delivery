# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# Malformed MXF files that made mxf2raw or bmxtranswrap crash, never end or use all the memory. They are written by
# malform_mxf.py from files written by raw2bmx.

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

# malform(<mode> <input> <output> [<argument>])
function(malform mode input output)
    execute_process(COMMAND ${PYTHON3} "${TEST_SOURCE_DIR}/malform_mxf.py" "${SMPTE_CHECK_DIR}" ${mode} ${input}
            ${output} ${ARGN}
        ERROR_VARIABLE error_output RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0)
        message(FATAL_ERROR "malform_mxf.py ${mode}: ${ret}\n${error_output}")
    endif()
endfunction()

# expect(<exit status> <description> <message regex> <command> [<args>...])
function(expect status description regex)
    execute_process(COMMAND ${ARGN} OUTPUT_VARIABLE output ERROR_VARIABLE error_output RESULT_VARIABLE ret
        TIMEOUT 60)
    check_sanitizer_output("${description}" "${error_output}")
    if(NOT ret STREQUAL status)
        message(FATAL_ERROR "${description}: exit status '${ret}', expected ${status}\n"
                            "Command: ${ARGN}\n${error_output}")
    endif()
    if(NOT "${output}${error_output}" MATCHES "${regex}")
        message(FATAL_ERROR "${description}: no message matching '${regex}'\n"
                            "Command: ${ARGN}\n${output}${error_output}")
    endif()
endfunction()

set(info ${MXF2RAW} --info)
set(tw ${BMXTRANSWRAP} -t op1a -o malformed_out.mxf)

create_essence(42 3 malformed_audio)
create_essence(2 3 malformed_dv)
run_cli(ok "create sound input" ${RAW2BMX} -t op1a -f 25 -o malformed_pcm.mxf --pcm malformed_audio)

# References between packages that never end
foreach(mode package-self package-pair)
    malform(${mode} malformed_pcm.mxf malformed_${mode}.mxf)
    expect(0 "${mode}, mxf2raw" "references itself" ${info} malformed_${mode}.mxf)
    expect(0 "${mode}, bmxtranswrap" "references itself" ${tw} malformed_${mode}.mxf)
endforeach()

# An Avid tagged value in its own attributes
run_cli(ok "create Avid input" ${RAW2BMX} -t avid -f 25 -o malformed_avid --tag name value --pcm malformed_audio)
file(GLOB avid_file malformed_avid*.mxf)
list(GET avid_file 0 avid_file)
malform(tagged-value-self ${avid_file} malformed_tagged_value.mxf)
expect(0 "tagged-value-self" "tagged value is referenced more than once" ${info} --avid malformed_tagged_value.mxf)

# Two Network Locators are valid: the essence is found. The files that refer to each other are opened once.
run_cli(ok "create AS-02 input" ${RAW2BMX} -t as02 -f 25 -o malformed_ext --pcm malformed_audio --pcm malformed_audio)
malform(two-locators malformed_ext/malformed_ext.mxf malformed_ext/malformed_loc2.mxf)
expect(0 "two-locators" "WAVE_PCM.*WAVE_PCM" ${info} malformed_ext/malformed_loc2.mxf)
run_cli(ok "create AS-02 input" ${RAW2BMX} -t as02 -f 25 -o malformed_ext1 --pcm malformed_audio)
malform(locator-url malformed_ext1/malformed_ext1.mxf malformed_a.mxf malformed_b.mxf)
malform(locator-url malformed_ext1/malformed_ext1.mxf malformed_b.mxf malformed_a.mxf)
expect(1 "external files that refer to each other" "refers back to a file that is being opened"
    ${info} malformed_a.mxf)

malform(zero-edit-rate malformed_pcm.mxf malformed_rate.mxf)
foreach(command "${info}" "${tw}")
    expect(1 "zero-edit-rate" "Cannot convert a position with a zero edit rate|Unsupported FSP track edit rate"
        ${command} malformed_rate.mxf)
endforeach()

malform(channel-count malformed_pcm.mxf malformed_channels.mxf)
expect(0 "channel-count, mxf2raw" "channel_count *: 0" ${info} malformed_channels.mxf)
expect(1 "channel-count, bmxtranswrap" "has zero channel count" ${tw} malformed_channels.mxf)

malform(previous-partition malformed_pcm.mxf malformed_partition.mxf)
expect(0 "previous-partition" "essence_type *: WAVE_PCM" ${info} malformed_partition.mxf)

run_cli(ok "create picture input" ${RAW2BMX} -t op1a -f 25 -o malformed_dv.mxf --iecdv25 malformed_dv)
malform(data-track malformed_dv.mxf malformed_data_track.mxf)
expect(1 "data-track" "data definition does not match the essence type" ${tw} malformed_data_track.mxf)

# An edit unit of three seconds: 'raw2bmx -f 1/3' crashed at the end and mxf2raw at the start
run_cli(ok "raw2bmx -f 1/3" ${RAW2BMX} -t op1a -f 1/3 -y 10:00:00:00 -o malformed_slow.mxf --pcm malformed_audio)
run_cli(ok "mxf2raw 1/3" ${info} malformed_slow.mxf)
