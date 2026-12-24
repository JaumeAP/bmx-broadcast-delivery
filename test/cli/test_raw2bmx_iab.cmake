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

# compare_files(same|different <description> <file> <file>): "different" is the negative control of the comparison
function(compare_files expected description file_a file_b)
    execute_process(COMMAND ${CMAKE_COMMAND} -E compare_files ${file_a} ${file_b}
        OUTPUT_QUIET ERROR_QUIET RESULT_VARIABLE ret)
    if((expected STREQUAL "same" AND NOT ret EQUAL 0) OR (expected STREQUAL "different" AND ret EQUAL 0))
        message(FATAL_ERROR "${description}: ${file_a} and ${file_b} are not ${expected}")
    endif()
endfunction()

# expect_refused(<description> <message regex> <command> [<args>...])
#   The command exits with status 1 and gives the reason: an exit status alone would pass for any other failure.
function(expect_refused description regex)
    execute_process(COMMAND ${ARGN} OUTPUT_VARIABLE output ERROR_VARIABLE error_output RESULT_VARIABLE ret)
    check_sanitizer_output("${description}" "${error_output}")
    if(NOT ret STREQUAL "1")
        message(FATAL_ERROR "${description}: exit status '${ret}', expected 1\nCommand: ${ARGN}\n${error_output}")
    endif()
    if(NOT "${output}${error_output}" MATCHES "${regex}")
        message(FATAL_ERROR "${description}: no message matching '${regex}'\nCommand: ${ARGN}\n${output}${error_output}")
    endif()
endfunction()

# expect_rdd60_checked(<description> <mxf filename> <IAFrame count of each IAB track>)
#   The SMPTE checker passes the file, and its RDD 60 rules ran on it and read the frames.
function(expect_rdd60_checked description filename frame_count)
    execute_process(COMMAND ${PYTHON3} ${SMPTE_CHECK} ${filename}
        OUTPUT_VARIABLE output ERROR_VARIABLE error_output RESULT_VARIABLE ret)
    if(NOT ret STREQUAL "0")
        message(FATAL_ERROR "${description}: exit status '${ret}', expected 0\n${output}${error_output}")
    endif()
    foreach(text "SMPTE RDD 60 applies" "rdd60:bitstream: ${frame_count} IAFrames read")
        string(FIND "${output}" "${text}" index)
        if(index LESS 0)
            message(FATAL_ERROR "${description}: the checker output lacks '${text}'\n${output}")
        endif()
    endforeach()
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
    expect_rdd60_checked("SMPTE check ${name}" iab_${name}.mxf 5)
endfunction()

wrap_iab(24 0 0 1 2 24/1 48000/1 24)
wrap_iab(25_16bit 1 0 0 2 25/1 48000/1 16)
wrap_iab(60_96k 5 1 1 1 60/1 96000/1 24)
wrap_iab(23976_6ch 9 0 1 6 24000/1001 48000/1 24)
compare_files(different "negative control of the comparison" iab_24 iab_25_16bit_ext_a0.raw)

# a fault in the third frame, or a truncated last frame, stops the writer with the reason
set(message_rate-change "has FrameRate 25/1, the track edit rate is 24/1")
set(message_depth-change "has SampleRate 48000/1 and BitDepth 16, the descriptor has 48000/1 and 24")
set(message_bad-tag "starts with tag 0x03, not the Preamble tag")
set(message_bad-version "IAFrame Version is 2")
set(message_short-element "runs past the IAFrame")
set(message_truncated "is not exactly one Preamble and IAFrame")
foreach(fault rate-change depth-change bad-tag bad-version short-element truncated)
    run_cli(ok "create ${fault}" ${create_iab} --fault ${fault} iab_${fault})
    expect_refused("raw2bmx --iab ${fault}" "${message_${fault}}"
                   ${RAW2BMX} -t op1a -o iab_${fault}.mxf --iab iab_${fault})
endforeach()
# an input that is no IAB at all
create_essence(42 3 iab_not_iab)
expect_refused("--iab with PCM input" "not the Preamble tag"
               ${RAW2BMX} -t op1a -o iab_not_iab.mxf --iab iab_not_iab)

# bmxparse reads the same frames, and stops with an error at the frame that is none
if(BMXPARSE)
    run_cli(ok "bmxparse iab" ${BMXPARSE} iab iab_24)
    expect_refused("bmxparse iab bad-tag" "not the Preamble tag" ${BMXPARSE} iab iab_bad-tag)
endif()

# RDD 60 frame wrapping only, in plain OP-1A only: not in an IMF Track File or another OP-1A flavour
expect_refused("--iab --clip-wrap" "IAB essence is frame wrapped only"
               ${RAW2BMX} -t op1a --clip-wrap -o iab_clip.mxf --iab iab_24)
foreach(clip_type imf as11op1a as02 rdd9 d10 avid wave)
    expect_refused("--iab -t ${clip_type}" "Essence type 'Immersive Audio Bitstream' @24/1 Hz not supported for clip type"
                   ${RAW2BMX} -t ${clip_type} -o iab_${clip_type} --iab iab_24)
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
expect_rdd60_checked("SMPTE check mix" iab_mix.mxf 5)
# one IAFrame per edit unit: 24 Hz IAFrames do not fit a 25 Hz picture
set(rate_mismatch "has FrameRate 24/1, the track edit rate is 25/1")
expect_refused("--iab at another rate than the picture" "${rate_mismatch}"
               ${RAW2BMX} -t op1a -f 25 -o iab_mismatch.mxf --avci100_1080i iab_avci --iab iab_24)
# without -f the IAFrame rate does not replace the rate read from the picture, whatever the input order
create_essence(54 5 iab_vc2)     # VC-2, 25 Hz in its sequence header
# 24 Hz in the MPEG-2 sequence header (frame rate code 2), which is not the 25 Hz default
mpeg2_frames(iab_mpeg2_24 1920 1080 2 125000 130 1)
run_cli(ok "--iab after a picture at the same rate" ${RAW2BMX} -t op1a -o iab_mpeg2_24.mxf --mpeg2lg iab_mpeg2_24
        --iab iab_24)
expect_info_item(iab_mpeg2_24.mxf edit_rate 24/1)
expect_refused("picture then --iab at another rate" "${rate_mismatch}"
               ${RAW2BMX} -t op1a -o iab_vc2_24.mxf --vc2 iab_vc2 --iab iab_24)
expect_refused("--iab then picture at another rate" "${rate_mismatch}"
               ${RAW2BMX} -t op1a -o iab_24_vc2.mxf --iab iab_24 --vc2 iab_vc2)
# a PCM track of silence takes its sample count from a PCM input, which an IAB input is not
expect_refused("silence track beside --iab only" "A silence track requires a PCM input track to take its format from"
               ${RAW2BMX} -t op1a -o iab_silence.mxf --track-map s2 --iab iab_24)
# --deint splits PCM channels only: the 2 channel IAB track stays one file
run_cli(ok "extract with --deint" ${MXF2RAW} --deint --ess-out iab_deint iab_24.mxf)
compare_files(same "round trip with --deint" iab_24 iab_deint_a0.raw)
# two IAB inputs: each is a track with its own descriptor; at different rates one of them cannot fit the edit rate
expect_refused("two --iab at different rates" "${rate_mismatch}"
               ${RAW2BMX} -t op1a -o iab_two_rates.mxf --iab iab_24 --iab iab_25_16bit)
run_cli(ok "two --iab at one rate" ${RAW2BMX} -t op1a -o iab_two.mxf --iab iab_24 --iab iab_24)
expect_rdd60_checked("SMPTE check two IAB tracks" iab_two.mxf 5)
