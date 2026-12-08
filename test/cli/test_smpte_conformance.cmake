# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# The file structure of each MXF output flavour is checked against SMPTE ST 377-1:2019 by
# tools/smpte_check/mxf_smpte_check.py: partition packs, byte counts, Primer Pack, Preface
# versions, Footer Partition and Random Index Pack.
#
# The Avid OP-Atom flavour is a known exception: it writes Preface Version 1.1 (the AAF SDK
# version that Avid applications expect) with partition version 1.2. The test checks that the
# checker reports this, and only this, error for it. See docs/standards_layers.md.

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

create_essence(42 25 smpte_audio)    # 24-bit PCM
create_essence(7 25 smpte_avci)      # AVC-Intra 100 1080i
create_essence(14 25 smpte_m2v)      # MPEG-2 Long GOP 422P@HL 1080i
create_essence(11 25 smpte_d10)      # D10 50Mbps
create_essence(33 25 smpte_vc3)      # VC-3 1238

set(audio -q 24 --pcm smpte_audio --pcm smpte_audio)

# smpte_check(<expected> <description> <file>...)
#   expected: "pass" for exit status 0, "fail" for exit status 1
function(smpte_check expected description)
    execute_process(COMMAND ${PYTHON3} ${SMPTE_CHECK} ${ARGN}
        OUTPUT_VARIABLE output
        ERROR_VARIABLE error_output
        RESULT_VARIABLE ret
    )
    if(expected STREQUAL "pass")
        set(expected_ret 0)
    else()
        set(expected_ret 1)
    endif()
    if(NOT ret STREQUAL "${expected_ret}")
        message(FATAL_ERROR "${description}: exit status '${ret}', expected '${expected}'\n${output}${error_output}")
    endif()
    set(smpte_output "${output}" PARENT_SCOPE)
endfunction()

run_cli(ok "op1a" ${RAW2BMX} -t op1a -f 25 -o smpte_op1a.mxf --avci100_1080i smpte_avci ${audio})
smpte_check(pass "op1a" smpte_op1a.mxf)

# Negative tests: byte-patched copies of smpte_op1a.mxf must each raise the expected ERROR
execute_process(COMMAND ${PYTHON3} ${SMPTE_MUTANTS} ${SMPTE_CHECK} smpte_op1a.mxf .
    OUTPUT_VARIABLE mutant_output
    ERROR_VARIABLE mutant_error
    RESULT_VARIABLE mutant_ret
)
if(NOT mutant_ret EQUAL 0)
    message(FATAL_ERROR "smpte_check_mutants.py: ${mutant_output}${mutant_error}")
endif()

run_cli(ok "op1a body partitions" ${RAW2BMX} -t op1a -f 25 --part 10 -o smpte_op1a_part.mxf
    --mpeg2lg_422p_hl_1080i smpte_m2v ${audio})
smpte_check(pass "op1a body partitions" smpte_op1a_part.mxf)

run_cli(ok "op1a min-part" ${RAW2BMX} -t op1a -f 25 --min-part -o smpte_op1a_min.mxf --vc3 smpte_vc3 ${audio})
smpte_check(pass "op1a min-part" smpte_op1a_min.mxf)

run_cli(ok "op1a single-pass" ${RAW2BMX} -t op1a -f 25 --single-pass -o smpte_op1a_sp.mxf --vc3 smpte_vc3 ${audio})
smpte_check(pass "op1a single-pass" smpte_op1a_sp.mxf)

run_cli(ok "op1a d10" ${RAW2BMX} -t op1a -f 25 -o smpte_op1a_d10.mxf --d10_50 smpte_d10 ${audio})
smpte_check(pass "op1a d10" smpte_op1a_d10.mxf)

run_cli(ok "rdd9" ${RAW2BMX} -t rdd9 -f 25 -o smpte_rdd9.mxf --mpeg2lg_422p_hl_1080i smpte_m2v ${audio})
smpte_check(pass "rdd9" smpte_rdd9.mxf)

run_cli(ok "d10" ${RAW2BMX} -t d10 -f 25 -o smpte_d10.mxf --d10_50 smpte_d10 -q 24 --pcm smpte_audio)
smpte_check(pass "d10" smpte_d10.mxf)

run_cli(ok "as11op1a" ${RAW2BMX} -t as11op1a -f 25 -o smpte_as11.mxf --avci100_1080i smpte_avci ${audio})
smpte_check(pass "as11op1a" smpte_as11.mxf)

run_cli(ok "as11d10" ${RAW2BMX} -t as11d10 -f 25 -o smpte_as11d10.mxf --d10_50 smpte_d10 -q 24 --pcm smpte_audio)
# D-10 keeps the SMPTE 377M-2004 in-file version 1.2: a WARN, not an ERROR
smpte_check(pass "as11d10" smpte_as11d10.mxf)

run_cli(ok "as02" ${RAW2BMX} -t as02 -f 25 -o smpte_as02 --avci100_1080i smpte_avci ${audio})
file(GLOB as02_files smpte_as02/*.mxf smpte_as02/media/*.mxf)
smpte_check(pass "as02" ${as02_files})

run_cli(ok "bmxtranswrap op1a to rdd9" ${BMXTRANSWRAP} -t rdd9 -o smpte_rewrap_rdd9.mxf smpte_op1a_part.mxf)
smpte_check(pass "bmxtranswrap op1a to rdd9" smpte_rewrap_rdd9.mxf)

run_cli(ok "avid" ${RAW2BMX} -t avid -f 25 -o smpte_avid --vc3 smpte_vc3 -q 24 --pcm smpte_audio)
smpte_check(fail "avid" smpte_avid_v1.mxf)
string(REGEX MATCHALL "ERROR[^\n]*" avid_errors "${smpte_output}")
list(LENGTH avid_errors avid_error_count)
if(NOT avid_error_count EQUAL 1 OR NOT avid_errors MATCHES "Preface in header partition: Version 1.1")
    message(FATAL_ERROR "avid: expected only the Preface Version 1.1 error\n${smpte_output}")
endif()
