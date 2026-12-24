# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# raw2bmx --iab: frame-wrapped Immersive Audio Bitstream in OP-1A (SMPTE RDD 60). The input is written by
# create_test_iab.py, so the expected values below come from its arguments and from the code tables of
# SMPTE ST 2098-2 (FrameRate, SampleRate, BitDepth), not from the writer. Each output is read back with mxf2raw,
# extracted and compared byte for byte with the input, and passed to the SMPTE checker.

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

set(create_iab ${PYTHON3} "${TEST_SOURCE_DIR}/create_test_iab.py")
set(frame_wrapped_label urn:smpte:ul:060e2b34.0401010d.0d010301.021d0102)    # RDD 60 Table 2

# expect_same(<description> <file> <file>) and expect_different: the negative control of the byte comparison
function(compare_files expected description file_a file_b)
    execute_process(COMMAND ${CMAKE_COMMAND} -E compare_files ${file_a} ${file_b}
        OUTPUT_QUIET ERROR_QUIET RESULT_VARIABLE ret)
    if((expected STREQUAL "same" AND NOT ret EQUAL 0) OR (expected STREQUAL "different" AND ret EQUAL 0))
        message(FATAL_ERROR "${description}: ${file_a} and ${file_b} are not ${expected}")
    endif()
endfunction()

# wrap_iab(<name> <FrameRate code> <SampleRate code> <BitDepth code> <channels>
#          <edit rate> <sampling rate> <bits per sample>)
function(wrap_iab name rate_code sample_code depth_code channels edit_rate sampling_rate bits)
    run_cli(ok "create ${name}" ${create_iab} --frame-rate-code ${rate_code} --sample-rate-code ${sample_code}
            --bit-depth-code ${depth_code} --channels ${channels} iab_${name})
    run_cli(ok "raw2bmx --iab ${name}" ${RAW2BMX} -t op1a -o iab_${name}.mxf --iab iab_${name})
    expect_essence_type(iab_${name}.mxf IAB)
    expect_info_item(iab_${name}.mxf ec_label ${frame_wrapped_label})
    expect_info_item(iab_${name}.mxf edit_rate ${edit_rate})
    expect_info_item(iab_${name}.mxf sampling_rate ${sampling_rate})
    expect_info_item(iab_${name}.mxf bits_per_sample ${bits})
    expect_info_item(iab_${name}.mxf channel_count ${channels})
    expect_info_item(iab_${name}.mxf duration "00:00:00:05 (count='5')")
    run_cli(ok "extract ${name}" ${MXF2RAW} --ess-out iab_${name}_ext iab_${name}.mxf)
    compare_files(same "round trip ${name}" iab_${name} iab_${name}_ext_a0.raw)
    run_cli(ok "SMPTE check ${name}" ${PYTHON3} ${SMPTE_CHECK} iab_${name}.mxf)
endfunction()

wrap_iab(24 0 0 1 2 24/1 48000/1 24)
wrap_iab(25_16bit 1 0 0 2 25/1 48000/1 16)
wrap_iab(60_96k 5 1 1 1 60/1 96000/1 24)
wrap_iab(23976_6ch 9 0 1 6 24000/1001 48000/1 24)
compare_files(different "negative control of the comparison" iab_24 iab_25_16bit_ext_a0.raw)

# a fault in the third frame, or a truncated last frame, stops the writer
foreach(fault rate-change depth-change bad-tag bad-version short-element truncated)
    run_cli(ok "create ${fault}" ${create_iab} --fault ${fault} iab_${fault})
    run_cli(fail "raw2bmx --iab ${fault}" ${RAW2BMX} -t op1a -o iab_${fault}.mxf --iab iab_${fault})
endforeach()
# an input that is no IAB at all
create_essence(42 3 iab_not_iab)
run_cli(fail "--iab with PCM input" ${RAW2BMX} -t op1a -o iab_not_iab.mxf --iab iab_not_iab)

# bmxparse reads the same frames, and stops with an error at the frame that is none
if(BMXPARSE)
    run_cli(ok "bmxparse iab" ${BMXPARSE} iab iab_24)
    run_cli(fail "bmxparse iab bad-tag" ${BMXPARSE} iab iab_bad-tag)
endif()

# RDD 60 frame wrapping only, in OP-1A only
run_cli(fail "--iab --clip-wrap" ${RAW2BMX} -t op1a --clip-wrap -o iab_clip.mxf --iab iab_24)
foreach(clip_type as02 rdd9 op1b d10 avid wave)
    run_cli(fail "--iab -t ${clip_type}" ${RAW2BMX} -t ${clip_type} -o iab_${clip_type} --iab iab_24)
endforeach()

# beside picture and PCM: the IAB element is variable-sized and follows the PCM element in the content package
create_essence(7 5 iab_avci)     # AVC-Intra 100 1080i
create_essence(42 5 iab_pcm)     # 24-bit PCM, 1 channel
run_cli(ok "--iab with picture and PCM" ${RAW2BMX} -t op1a -f 25 -o iab_mix.mxf --avci100_1080i iab_avci
        -q 24 --pcm iab_pcm --iab iab_25_16bit)
expect_essence_type(iab_mix.mxf IAB)
expect_essence_type(iab_mix.mxf AVCI_100_1080i)
expect_essence_type(iab_mix.mxf WAVE_PCM)
run_cli(ok "extract mix" ${MXF2RAW} --ess-out iab_mix_ext iab_mix.mxf)
compare_files(same "round trip beside picture and PCM" iab_25_16bit iab_mix_ext_a1.raw)
compare_files(same "PCM beside IAB" iab_pcm iab_mix_ext_a0.raw)
run_cli(ok "SMPTE check mix" ${PYTHON3} ${SMPTE_CHECK} iab_mix.mxf)
# one IAFrame per edit unit: 24 Hz IAFrames do not fit a 25 Hz picture
run_cli(fail "--iab at another rate than the picture" ${RAW2BMX} -t op1a -f 25 -o iab_mismatch.mxf
        --avci100_1080i iab_avci --iab iab_24)
# without -f the IAFrame rate does not replace the rate read from the picture, whatever the input order
create_essence(54 5 iab_vc2)    # VC-2, 25 Hz in its sequence header
run_cli(ok "--iab after a picture with its own rate" ${RAW2BMX} -t op1a -o iab_vc2_25.mxf --vc2 iab_vc2
        --iab iab_25_16bit)
expect_info_item(iab_vc2_25.mxf edit_rate 25/1)
run_cli(fail "picture then --iab at another rate" ${RAW2BMX} -t op1a -o iab_vc2_24.mxf --vc2 iab_vc2 --iab iab_24)
run_cli(fail "--iab then picture at another rate" ${RAW2BMX} -t op1a -o iab_24_vc2.mxf --iab iab_24 --vc2 iab_vc2)
# two IAB inputs at different rates
run_cli(fail "two --iab at different rates" ${RAW2BMX} -t op1a -o iab_two_rates.mxf --iab iab_24 --iab iab_25_16bit)
run_cli(ok "two --iab at one rate" ${RAW2BMX} -t op1a -o iab_two.mxf --iab iab_24 --iab iab_24)
run_cli(ok "SMPTE check two IAB tracks" ${PYTHON3} ${SMPTE_CHECK} iab_two.mxf)
