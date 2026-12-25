# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# bmxtranswrap option values outside the range of the field they are stored in are rejected, the
# boundary values are accepted, and the transwrap paths changed along with them work

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

create_essence(42 6 tw_opt_audio)    # 24-bit PCM, 1 channel
create_essence(7 6 tw_opt_avci)      # AVC-Intra 100 1080i
create_essence(14 24 tw_opt_mpeg2lg) # MPEG-2 Long GOP 422P@HL 1080i with B-frames

run_cli(ok "create AVC-Intra input" ${RAW2BMX} -t op1a -f 25 -o tw_opt_avci.mxf
        --avci100_1080i tw_opt_avci -q 24 --pcm tw_opt_audio)
run_cli(ok "create MPEG-2 Long GOP input" ${RAW2BMX} -t op1a -f 25 -o tw_opt_mpeg2lg.mxf
        --mpeg2lg_422p_hl_1080i tw_opt_mpeg2lg)

set(tw_out tw_opt_out.mxf)
set(tw ${BMXTRANSWRAP} -t op1a -o ${tw_out})

# int8_t values. Where mxf2raw --info shows the value, it is read back from the output file to show
# that it did not wrap; it doesn't show the reference audio alignment level and scanning direction.
run_cli(fail "--ref-audio-align-level -129" ${tw} --ref-audio-align-level -129 tw_opt_avci.mxf)
run_cli(fail "--ref-audio-align-level 128" ${tw} --ref-audio-align-level 128 tw_opt_avci.mxf)
run_cli(ok "--ref-audio-align-level -128" ${tw} --ref-audio-align-level -128 tw_opt_avci.mxf)
run_cli(fail "--audio-ref 128" ${tw} --audio-ref 128 tw_opt_avci.mxf)
run_cli(ok "--audio-ref -128" ${tw} --audio-ref -128 tw_opt_avci.mxf)
expect_info_item(${tw_out} audio_ref_level -128)
run_cli(fail "--dial-norm -129" ${tw} --dial-norm -129 tw_opt_avci.mxf)
run_cli(ok "--dial-norm 127" ${tw} --dial-norm 127 tw_opt_avci.mxf)
expect_info_item(${tw_out} dial_norm 127)

# uint8_t values
run_cli(fail "--scan-dir 256" ${tw} --scan-dir 256 tw_opt_avci.mxf)
run_cli(ok "--scan-dir 255" ${tw} --scan-dir 255 tw_opt_avci.mxf)
run_cli(fail "--afd 256" ${tw} --afd 256 tw_opt_avci.mxf)
run_cli(ok "--afd 255" ${tw} --afd 255 tw_opt_avci.mxf)
# the AFD is read back as its 4-bit code, 255 & 0x0f = 15; mxf2raw shows no afd item for a value that
# wrapped to 0
expect_info_item(${tw_out} afd 15)

# --rdd6-lines line numbers are stored in uint16_t. Without --rdd6 the lines are not used.
run_cli(ok "--rdd6-lines 9,572" ${tw} --rdd6-lines 9,572 tw_opt_avci.mxf)
run_cli(ok "--rdd6-lines 65535" ${tw} --rdd6-lines 65535 tw_opt_avci.mxf)
run_cli(fail "--rdd6-lines 65536" ${tw} --rdd6-lines 65536 tw_opt_avci.mxf)
run_cli(fail "--rdd6-lines 9,65536" ${tw} --rdd6-lines 9,65536 tw_opt_avci.mxf)

# --rdd36-comp-depth is 8 or 10
run_cli(fail "--rdd36-comp-depth 9" ${tw} --rdd36-comp-depth 9 tw_opt_avci.mxf)
run_cli(ok "--rdd36-comp-depth 10" ${tw} --rdd36-comp-depth 10 tw_opt_avci.mxf)

# output filename pattern with a single essence type and with mixed essence types
# file(GLOB) is case insensitive on case insensitive file systems: the names are checked with a case
# sensitive regular expression
# expect_pattern_output(<description> <type value>)
function(expect_pattern_output description type_value)
    file(GLOB pattern_files "tw_opt_*_*-*.mxf")
    set(matched_files)
    foreach(pattern_file ${pattern_files})
        get_filename_component(pattern_name ${pattern_file} NAME)
        if(pattern_name MATCHES "^tw_opt_${type_value}_[0-9a-f]+(-[0-9a-f]+)+\\.mxf$")
            list(APPEND matched_files ${pattern_file})
        endif()
    endforeach()
    if(NOT matched_files)
        message(FATAL_ERROR "No output file matching the filename pattern 'tw_opt_{type}_{fp_uuid}.mxf' for "
                            "${description}: '${pattern_files}'")
    endif()
    file(REMOVE ${matched_files})
endfunction()

run_cli(ok "-o pattern video" ${BMXTRANSWRAP} -t op1a -o "tw_opt_{type}_{fp_uuid}.mxf" tw_opt_mpeg2lg.mxf)
expect_pattern_output("video" video)
run_cli(ok "-o pattern mixed" ${BMXTRANSWRAP} -t op1a -o "tw_opt_{type}_{fp_uuid}.mxf" tw_opt_avci.mxf)
expect_pattern_output("mixed types" mixed)

# input file MD5
run_cli(ok "--input-file-md5" ${tw} --input-file-md5 tw_opt_avci.mxf)

# AS-02 output with precharge and rollout: a start and duration inside a long GOP
run_cli(ok "as02 precharge and rollout" ${BMXTRANSWRAP} -t as02 -o tw_opt_as02 --start 4 --dur 9 tw_opt_mpeg2lg.mxf)

# AS-11 descriptive metadata pass-through
run_cli(ok "create AS-11 input" ${RAW2BMX} -t as11op1a -f 25 -y 09:58:00:00 -o tw_opt_as11.mxf
        --dm-file as11 "${TEST_SOURCE_DIR}/../as11/as11_core_framework.txt"
        --dm-file dpp "${TEST_SOURCE_DIR}/../as11/ukdpp_framework.txt"
        --avci100_1080i tw_opt_avci -q 24 --pcm tw_opt_audio)
run_cli(ok "--pass-dm as11" ${BMXTRANSWRAP} -t as11op1a -o tw_opt_as11_out.mxf --pass-dm tw_opt_as11.mxf)
run_cli(fail "--pass-dm as11 partial" ${BMXTRANSWRAP} -t as11op1a -o tw_opt_as11_out.mxf --pass-dm --dur 2
        tw_opt_as11.mxf)
# single pass writes with the input duration known: the footer partition offset is set in the header
create_essence(11 3 tw_opt_d10)
run_cli(ok "create D-10 input" ${RAW2BMX} -t d10 -f 25 -o tw_opt_d10.mxf --d10_50 tw_opt_d10 -q 24 --pcm tw_opt_audio)
run_cli(ok "d10 single pass" ${BMXTRANSWRAP} -t d10 --single-pass -o tw_opt_d10_out.mxf tw_opt_d10.mxf)
run_cli(ok "op1a single pass" ${BMXTRANSWRAP} -t op1a --single-pass -o tw_opt_op1a_out.mxf tw_opt_d10.mxf)

# the field dominance and display F2 offset are copied from JPEG 2000 and JPEG XS input descriptors
run_cli(ok "create JPEG 2000 input" ${RAW2BMX} -t op1a -f 25 -o tw_opt_j2c.mxf --field-dom 1 --display-f2-offset 0
        --j2c_cdci "${TEST_SOURCE_DIR}/../jpeg2000/image_yuv_0001.j2c")
run_cli(ok "JPEG 2000 transwrap" ${BMXTRANSWRAP} -t op1a -o tw_opt_j2c_out.mxf tw_opt_j2c.mxf)
run_cli(ok "create JPEG XS input" ${RAW2BMX} -t op1a -f 25 -o tw_opt_jxs.mxf --field-dom 1 --display-f2-offset 0
        --jxs_cdci "${TEST_SOURCE_DIR}/../jpegxs/Blender_Sequence_FullHD_1920x1080_8b_422_00000.jxs")
run_cli(ok "JPEG XS transwrap" ${BMXTRANSWRAP} -t op1a -o tw_opt_jxs_out.mxf tw_opt_jxs.mxf)

# AS-10 descriptive metadata pass-through: the HIGH_HD_2014 shim requires 8 PCM channels
create_essence(42 24 tw_opt_audio_24)
set(as10_audio)
foreach(channel RANGE 1 8)
    list(APPEND as10_audio -q 24 --locked true --pcm tw_opt_audio_24)
endforeach()
run_cli(ok "create AS-10 input" ${RAW2BMX} -t as10 -f 25 -y 22:22:22:22 --single-pass -o tw_opt_as10.mxf
        --dm-file as10 "${TEST_SOURCE_DIR}/../as10/as10_core_framework.txt" --shim-name high_hd_2014
        --mpeg2lg_422p_hl_1080i tw_opt_mpeg2lg ${as10_audio})
run_cli(ok "--pass-dm as10" ${BMXTRANSWRAP} -t as10 -o tw_opt_as10_out.mxf --shim-name high_hd_2014 --pass-dm
        tw_opt_as10.mxf)

run_cli(fail "--pass-dm as11 multiple inputs" ${BMXTRANSWRAP} -t as11op1a -o tw_opt_as11_out.mxf --pass-dm
        tw_opt_as11.mxf tw_opt_as11.mxf)

# Several input files that the sequence reader refuses give the error and exit status 1, not a crash
run_cli(ok "create 1st sequence input" ${RAW2BMX} -t op1a -f 25 -y 10:00:00:00 -o tw_opt_seq1.mxf
        --avci100_1080i tw_opt_avci)
run_cli(ok "create 2nd sequence input" ${RAW2BMX} -t op1a -f 25 -y 11:00:00:00 -o tw_opt_seq2.mxf
        --avci100_1080i tw_opt_avci)

function(expect_refused description expected_error)
    execute_process(COMMAND ${ARGN} OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 1 OR NOT err MATCHES "${expected_error}")
        message(FATAL_ERROR "${description}: not refused with exit status 1 (${ret}): ${err}")
    endif()
endfunction()

foreach(tool "${tw}" "${MXF2RAW}")
    expect_refused("timecode discontinuity" "Timecode discontinuity between sequence track segments"
        ${tool} tw_opt_seq1.mxf tw_opt_seq2.mxf)
endforeach()

# Groups with essence in external files (AS-02 version files)
run_cli(ok "create AS-02 input" ${RAW2BMX} -t as02 -f 25 -o tw_opt_ext --avci100_1080i tw_opt_avci
        -q 24 --pcm tw_opt_audio)
foreach(input tw_opt_ext/tw_opt_ext.mxf tw_opt_seq1.mxf)
    run_cli(ok "group with external essence" ${tw} --group ${input} tw_opt_ext/tw_opt_ext.mxf)
    run_cli(ok "mxf2raw group with external essence" ${MXF2RAW} --group ${input} tw_opt_ext/tw_opt_ext.mxf)
endforeach()

# Timed text and several input files without --group. Files with the same Material Package are one
# segment and the timed text is kept; timed text in more than one segment is left out with a warning.
set(tt_manifest "${TEST_SOURCE_DIR}/../timed_text/manifest_1.txt")
set(tt_text "${TEST_SOURCE_DIR}/../timed_text/text_example.xml.bin")
run_cli(ok "create timed text input" ${RAW2BMX} --regtest -t op1a -f 25 -y 10:00:00:00 -o tw_opt_tt.mxf
        --tt "${tt_manifest}" --avci100_1080i tw_opt_avci)
run_cli(ok "create sound input" ${RAW2BMX} --regtest -t op1a -f 25 -y 10:00:00:00 -o tw_opt_tt_sound.mxf
        -q 24 --pcm tw_opt_audio)
run_cli(ok "timed text in one segment" ${tw} tw_opt_tt.mxf tw_opt_tt_sound.mxf)
file(GLOB old_text tw_opt_tt_ess*)
if(old_text)
    file(REMOVE ${old_text})
endif()
run_cli(ok "extract timed text" ${MXF2RAW} -p tw_opt_tt_ess ${tw_out})
file(GLOB text tw_opt_tt_ess*_d0.xml)
if(NOT text)
    message(FATAL_ERROR "timed text in one segment: no timed text in the output")
endif()
file(MD5 "${text}" text_md5)
file(MD5 "${tt_text}" expected_text_md5)
if(NOT text_md5 STREQUAL expected_text_md5)
    message(FATAL_ERROR "timed text in one segment: the output text differs from the input")
endif()

foreach(index 1 2)
    math(EXPR start_frame "(${index} - 1) * 6")
    run_cli(ok "create timed text segment ${index}" ${RAW2BMX} -t op1a -f 25 -y 10:00:00:0${start_frame}
            -o tw_opt_tt_seg${index}.mxf --tt "${tt_manifest}" --avci100_1080i tw_opt_avci)
endforeach()
execute_process(COMMAND ${tw} tw_opt_tt_seg1.mxf tw_opt_tt_seg2.mxf
    OUTPUT_VARIABLE out ERROR_VARIABLE err RESULT_VARIABLE ret)
check_sanitizer_output("timed text in two segments" "${err}")
if(NOT ret EQUAL 0 OR NOT "${out}${err}" MATCHES "Joining timed text from a sequence of files is not supported")
    message(FATAL_ERROR "timed text in two segments: no warning (${ret}): ${out}${err}")
endif()
mxf_info(info ${tw_out})
get_info_values(essence_types "${info}" essence_type)
if(NOT essence_types STREQUAL "AVCI_100_1080i")
    message(FATAL_ERROR "timed text in two segments: unexpected output tracks '${essence_types}'")
endif()
