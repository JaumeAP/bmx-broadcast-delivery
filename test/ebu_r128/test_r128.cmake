# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# bmxloudness against the EBU Tech 3341 and Tech 3342 minimum requirements test cases.
# Tolerances of Tech 3341: loudness +/-0.1 LU, true peak +0.2/-0.4 dB; of Tech 3342: loudness range +/-1 LU.

execute_process(COMMAND ${PYTHON3} ${TEST_SOURCE_DIR}/make_r128_signals.py .
    RESULT_VARIABLE ret
)
if(NOT ret EQUAL 0)
    message(FATAL_ERROR "make_r128_signals.py failed: ${ret}")
endif()

# expect(<file> <item> <expected> <tolerance below> <tolerance above> [<bmxloudness option>...])
function(expect file item expected below above)
    execute_process(COMMAND ${BMXLOUDNESS} ${ARGN} ${file}
        OUTPUT_VARIABLE output
        RESULT_VARIABLE ret
    )
    if(NOT ret EQUAL 0)
        message(FATAL_ERROR "bmxloudness ${file}: exit status ${ret}")
    endif()
    if(NOT output MATCHES "${item}: (-?[0-9.]+)")
        message(FATAL_ERROR "bmxloudness ${file}: no ${item}\n${output}")
    endif()
    set(value ${CMAKE_MATCH_1})
    # compare in tenths: the values are printed with one decimal
    string(REPLACE "." "" value_t "${value}")
    string(REPLACE "." "" expected_t "${expected}")
    string(REPLACE "." "" below_t "${below}")
    string(REPLACE "." "" above_t "${above}")
    math(EXPR low "${expected_t} - ${below_t}")
    math(EXPR high "${expected_t} + ${above_t}")
    if(value_t LESS low OR value_t GREATER high)
        message(FATAL_ERROR "bmxloudness ${file}: ${item} ${value}, expected ${expected} (-${below} +${above})")
    endif()
endfunction()

foreach(item integrated_lufs max_momentary_lufs max_short_term_lufs)
    expect(r128_case1.wav ${item} -23.0 0.1 0.1)
    expect(r128_case2.wav ${item} -33.0 0.1 0.1)
endforeach()
# one of the two channels: 3.01 dB below the stereo value
expect(r128_case1.wav integrated_lufs -26.0 0.1 0.1 --weights 1,0)
# the LFE counts for the true peak and not for the loudness; a channel of weight 0 for neither
expect(r128_lfe.wav integrated_lufs -26.0 0.1 0.1 --weights 1,lfe)
expect(r128_lfe.wav true_peak_dbtp -10.0 0.1 0.1 --weights 1,lfe)
expect(r128_lfe.wav true_peak_dbtp -23.0 0.1 0.1 --weights 1,0)
expect(r128_case3.wav integrated_lufs -23.0 0.1 0.1)
expect(r128_case4.wav integrated_lufs -23.0 0.1 0.1)
expect(r128_case5.wav integrated_lufs -23.0 0.1 0.1)
expect(r128_case6.wav integrated_lufs -23.0 0.1 0.1 --weights 1,1,1,1.41,1.41)
# constant loudness: the maximum is the same as the mean over the file
foreach(item integrated_lufs max_short_term_lufs)
    expect(r128_case9.wav ${item} -23.0 0.1 0.1)
endforeach()
foreach(item integrated_lufs max_momentary_lufs)
    expect(r128_case12.wav ${item} -23.0 0.1 0.1)
endforeach()
foreach(i RANGE 19)
    expect(r128_case10_${i}.wav max_short_term_lufs -23.0 0.1 0.1)
    expect(r128_case13_${i}.wav max_momentary_lufs -23.0 0.1 0.1)
endforeach()
foreach(case 15 16 17 18)
    expect(r128_case${case}.wav true_peak_dbtp -6.0 0.4 0.2)
endforeach()
expect(r128_case19.wav true_peak_dbtp 3.0 0.4 0.2)
foreach(case 20 21 22 23)
    expect(r128_case${case}.wav true_peak_dbtp 0.0 0.4 0.2)
endforeach()
# less than 3 s: no short-term loudness
execute_process(COMMAND ${BMXLOUDNESS} r128_case13_0.wav OUTPUT_VARIABLE output RESULT_VARIABLE ret)
if(NOT ret EQUAL 0 OR NOT output MATCHES "max_short_term_lufs: -inf\n")
    message(FATAL_ERROR "short-term loudness of 1.4 s: exit status ${ret}\n${output}")
endif()
expect(r128_lra4.wav loudness_range_lu 15.0 1.0 1.0)
expect(r128_lra1.wav loudness_range_lu 10.0 1.0 1.0)
expect(r128_lra2.wav loudness_range_lu 5.0 1.0 1.0)
expect(r128_lra3.wav loudness_range_lu 20.0 1.0 1.0)
expect(r128_tp.wav true_peak_dbtp -6.0 0.1 0.1)
expect(r128_tp.wav sample_peak_dbfs -9.0 0.1 0.1)

# target checks: exit status 0 when met, 1 when not
execute_process(COMMAND ${BMXLOUDNESS} --target -23 --tolerance 1 --max-tp -1 r128_case1.wav
    OUTPUT_QUIET RESULT_VARIABLE ret)
if(NOT ret EQUAL 0)
    message(FATAL_ERROR "--target -23 on case 1: exit status ${ret}, expected 0")
endif()
execute_process(COMMAND ${BMXLOUDNESS} --target -23 --tolerance 1 r128_case5.wav
    OUTPUT_QUIET RESULT_VARIABLE ret)
if(NOT ret EQUAL 0)
    message(FATAL_ERROR "--target -23 on case 5: exit status ${ret}, expected 0")
endif()
execute_process(COMMAND ${BMXLOUDNESS} --target -23 --tolerance 1 r128_case2.wav
    OUTPUT_QUIET RESULT_VARIABLE ret)
if(NOT ret EQUAL 1)
    message(FATAL_ERROR "--target -23 on case 2 (-33 LUFS): exit status ${ret}, expected 1")
endif()
execute_process(COMMAND ${BMXLOUDNESS} --max-tp -9 r128_tp.wav
    OUTPUT_QUIET RESULT_VARIABLE ret)
if(NOT ret EQUAL 1)
    message(FATAL_ERROR "--max-tp -9 on the true peak signal: exit status ${ret}, expected 1")
endif()
# samples with no header, from a file and from the standard input
expect(r128_lfe.pcm integrated_lufs -26.0 0.1 0.1 --pcm 2,24 --weights 1,lfe)
execute_process(COMMAND ${BMXLOUDNESS} --pcm 2,24 --weights 1,lfe -
    INPUT_FILE r128_lfe.pcm OUTPUT_VARIABLE output RESULT_VARIABLE ret)
if(NOT ret EQUAL 0 OR NOT output MATCHES "duration_seconds: 5.000\nintegrated_lufs: -26.0\nmax_mom.*true_peak_dbtp: -10.0")
    message(FATAL_ERROR "--pcm from the standard input: exit status ${ret}\n${output}")
endif()
foreach(arguments "-" "--pcm;2,24;." "--pcm;2;-" "--pcm;0,24;-" "--pcm;2,20;-" "--pcm;2,24x;-")
    execute_process(COMMAND ${BMXLOUDNESS} ${arguments}
        INPUT_FILE r128_lfe.pcm OUTPUT_QUIET ERROR_QUIET RESULT_VARIABLE ret)
    if(NOT ret EQUAL 2)
        message(FATAL_ERROR "bmxloudness ${arguments}: exit status ${ret}, expected 2")
    endif()
endforeach()
execute_process(COMMAND ${BMXLOUDNESS} --target x r128_case1.wav
    OUTPUT_QUIET ERROR_QUIET RESULT_VARIABLE ret)
if(NOT ret EQUAL 2)
    message(FATAL_ERROR "--target x: exit status ${ret}, expected 2")
endif()
