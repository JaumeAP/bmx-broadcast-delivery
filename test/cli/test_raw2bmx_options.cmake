# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# raw2bmx option values outside the range of the field they are stored in are rejected, and the
# boundary values are accepted. Where mxf2raw --info shows the value, it is read back from the
# output file to show that it did not wrap.

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

create_essence(42 3 raw2bmx_opt_audio)    # 24-bit PCM, 1 channel
create_essence(7 3 raw2bmx_opt_avci)      # AVC-Intra 100 1080i
create_essence(17 3 raw2bmx_opt_unc)      # uncompressed SD

set(out_file raw2bmx_opt_out.mxf)
set(out -o ${out_file})
set(op1a ${RAW2BMX} -t op1a -f 25 ${out})
set(audio -q 24 --pcm raw2bmx_opt_audio)
set(avci --avci100_1080i raw2bmx_opt_avci)

# --ref-audio-align-level is stored in an int8_t. mxf2raw --info doesn't show the reference audio
# alignment level, so the accepted values are not read back.
run_cli(fail "--ref-audio-align-level -129" ${op1a} --ref-audio-align-level -129 ${audio})
run_cli(fail "--ref-audio-align-level 128" ${op1a} --ref-audio-align-level 128 ${audio})
run_cli(ok "--ref-audio-align-level -128" ${op1a} --ref-audio-align-level -128 ${audio})
run_cli(ok "--ref-audio-align-level 127" ${op1a} --ref-audio-align-level 127 ${audio})

# --audio-ref and --dial-norm are stored in an int8_t
run_cli(fail "--audio-ref 128" ${op1a} --audio-ref 128 ${audio})
run_cli(ok "--audio-ref -128" ${op1a} --audio-ref -128 ${audio})
expect_info_item(${out_file} audio_ref_level -128)
run_cli(ok "--audio-ref 127" ${op1a} --audio-ref 127 ${audio})
expect_info_item(${out_file} audio_ref_level 127)
run_cli(fail "--dial-norm 128" ${op1a} --dial-norm 128 ${audio})
run_cli(ok "--dial-norm 127" ${op1a} --dial-norm 127 ${audio})
expect_info_item(${out_file} dial_norm 127)
run_cli(ok "--dial-norm -128" ${op1a} --dial-norm -128 ${audio})
expect_info_item(${out_file} dial_norm -128)

# --afd takes the 4-bit codes of SMPTE ST 2016-1, 0 (undefined) included
run_cli(ok "--afd 0" ${RAW2BMX} -t avid -f 25 -o raw2bmx_opt_afd0 --afd 0 --mjpeg21 raw2bmx_opt_unc)
run_cli(fail "--afd 256" ${op1a} --afd 256 ${audio})
run_cli(fail "--afd -1" ${op1a} --afd -1 ${audio})

# -s is stored in the int32_t numerator of a rational
run_cli(fail "-s 0" ${op1a} -s 0 ${audio})
run_cli(fail "-s 2147483648" ${op1a} -s 2147483648 ${audio})
run_cli(fail "-s 4294967296" ${op1a} -s 4294967296 ${audio})
run_cli(ok "-s 48000" ${op1a} -s 48000 ${audio})
# accepted by the option parser, rejected by the writer
run_cli(fail "-s 2147483647" ${op1a} -s 2147483647 ${audio})

# --audio-chan is stored in a uint16_t channel count. The upper bound 65535 is not tested: the raw PCM
# input is deinterleaved into one track per channel.
run_cli(fail "--audio-chan 0" ${op1a} --audio-chan 0 ${audio})
run_cli(fail "--audio-chan -1" ${op1a} --audio-chan -1 ${audio})
run_cli(fail "--audio-chan 65536" ${op1a} --audio-chan 65536 ${audio})
# raw PCM input with more than 1 channel is deinterleaved
create_essence(1 3 raw2bmx_opt_audio_16)
run_cli(ok "--audio-chan 2" ${op1a} -q 16 --audio-chan 2 --pcm raw2bmx_opt_audio_16)

# --height must be positive
run_cli(fail "--height 0" ${op1a} --height 0 --unc raw2bmx_opt_unc)
run_cli(fail "--height -1" ${op1a} --height -1 --unc raw2bmx_opt_unc)
run_cli(ok "--height 576" ${op1a} --height 576 --unc raw2bmx_opt_unc)
expect_info_item(${out_file} stored_height 576)
run_cli(ok "--height 592 avid" ${RAW2BMX} -t avid -f 25 -o raw2bmx_opt_avid --height 592 --unc raw2bmx_opt_unc)
expect_info_item(raw2bmx_opt_avid_v1.mxf stored_height 592)

# --scan-dir is stored in a uint8_t. mxf2raw --info doesn't show the scanning direction, so the
# accepted value is not read back.
run_cli(fail "--scan-dir 256" ${op1a} --scan-dir 256 ${avci})
run_cli(ok "--scan-dir 255" ${op1a} --scan-dir 255 ${avci})

# -c component depth
run_cli(ok "-c 8" ${op1a} -c 8 --unc raw2bmx_opt_unc)
run_cli(fail "-c 9" ${op1a} -c 9 --unc raw2bmx_opt_unc)

# --aux timecode fields are stored in int16_t
run_cli(fail "--aux 32768:00:00:00" ${RAW2BMX} -t avid -f 25 -o raw2bmx_opt_avid --aux 32768:00:00:00 ${avci})
run_cli(ok "--aux 01:00:00:00" ${RAW2BMX} -t avid -f 25 -o raw2bmx_opt_avid --aux 01:00:00:00 ${avci})
# auxiliary timecodes in a tape and in an import physical source package, and the import locator read back
run_cli(ok "--aux with --tape" ${RAW2BMX} -t avid -f 25 -o raw2bmx_opt_avid_tape --tape tape1
        --aux 01:00:00:00 --aux 02:00:00:00 ${avci})
run_cli(ok "--aux with --import" ${RAW2BMX} -t avid -f 25 -o raw2bmx_opt_avid_import
        --import file:///media/source.mov --aux 01:00:00:00 ${avci})
file(GLOB import_files "raw2bmx_opt_avid_import*.mxf")
if(NOT import_files)
    message(FATAL_ERROR "No output file matching 'raw2bmx_opt_avid_import*.mxf'")
endif()
foreach(import_file ${import_files})
    run_cli(ok "read --import locator" ${MXF2RAW} --info --avid ${import_file})
endforeach()

# -y timecode fields
run_cli(fail "-y -1:00:00:00" ${op1a} -y -1:00:00:00 ${avci})
run_cli(fail "-y 00:00:00:32768" ${op1a} -y 00:00:00:32768 ${avci})
run_cli(ok "-y 23:59:59:24" ${op1a} -y 23:59:59:24 ${avci})

# -f rational parts are stored in int32_t
run_cli(fail "-f 2147483648" ${RAW2BMX} -t op1a -f 2147483648 ${out} ${avci})
run_cli(fail "-f 25/2147483648" ${RAW2BMX} -t op1a -f 25/2147483648 ${out} ${avci})

# --part in seconds with an 's' suffix
run_cli(ok "--part 1s" ${op1a} --part 1s ${avci})
run_cli(ok "--part 0.5s" ${op1a} --part 0.5s ${avci})
run_cli(fail "--part 1sx" ${op1a} --part 1sx ${avci})
run_cli(fail "--part xs" ${op1a} --part xs ${avci})
# an essence type that the clip type doesn't support
run_cli(fail "avci in d10" ${RAW2BMX} -t d10 -f 25 -o raw2bmx_opt_d10.mxf ${avci})
# Avid MJPEG with the AFD set: the uncompressed test essence has no MJPEG frames, so the MJPEG parser
# finds none and an empty clip is written without an error
run_cli(ok "avid --mjpeg21" ${RAW2BMX} -t avid -f 25 -o raw2bmx_opt_mjpeg --afd 10 --mjpeg21 raw2bmx_opt_unc)
expect_essence_type(raw2bmx_opt_mjpeg_v1.mxf MJPEG_2_1)

# AS-02 essence partitions every frame
run_cli(ok "as02 --part 1" ${RAW2BMX} -t as02 -f 25 -o raw2bmx_opt_as02 --part 1 ${avci})

# --create-date and --prod-info ranges
run_cli(ok "--create-date" ${op1a} --create-date 2026-12-06T10:20:30:249 ${avci})
run_cli(fail "--create-date month 13" ${op1a} --create-date 2026-13-06T10:20:30:0 ${avci})
run_cli(fail "--create-date qmsec 250" ${op1a} --create-date 2026-12-06T10:20:30:250 ${avci})
set(prod_uid b8604d31-2e15-4799-a3c6-047ed0e6f9a1)
run_cli(ok "--prod-info version 65535" ${op1a} --prod-info company product 65535.65535.65535.65535.6 vstring
        ${prod_uid} ${avci})
expect_info_item(${out_file} product_version 65535.65535.65535.65535.6)
run_cli(fail "--prod-info version major 65536" ${op1a} --prod-info company product 65536.0.0.0.0 vstring
        ${prod_uid} ${avci})
run_cli(fail "--prod-info version release 65536" ${op1a} --prod-info company product 0.0.0.0.65536 vstring
        ${prod_uid} ${avci})

# --display-primaries and --display-white-point uint16_t values. mxf2raw --info doesn't show them, so
# the accepted values are not read back.
run_cli(ok "--display-primaries 65535" ${op1a} --display-primaries 1,2,3,4,5,65535 ${avci})
run_cli(fail "--display-primaries 65536" ${op1a} --display-primaries 1,2,3,4,5,65536 ${avci})
run_cli(ok "--display-white-point 65535" ${op1a} --display-white-point 65535,0 ${avci})
run_cli(fail "--display-white-point 65536" ${op1a} --display-white-point 65536,0 ${avci})

# a timed text manifest whose file can't be opened
file(WRITE raw2bmx_opt_manifest.txt "file: raw2bmx_opt_missing.xml\nprofile: imsc1/text\nencoding: UTF-8\n")
run_cli(fail "--tt missing file" ${op1a} --dur 3 --tt raw2bmx_opt_manifest.txt)

# --st379-2 with a timed text track only: there is no file source package for the picture
# essence descriptor
run_cli(ok "--st379-2 timed text only" ${op1a} --dur 3 --st379-2 --tt "${TEST_SOURCE_DIR}/../timed_text/manifest_1.txt")

# output filename pattern variables are case insensitive
run_cli(ok "-o pattern" ${RAW2BMX} -t op1a -f 25 -o "raw2bmx_opt_{Type}_{MP_UMID}_{fp_uuid}.mxf" ${avci})
# {Type} starts with an uppercase letter: the value is uppercase. file(GLOB) is case insensitive on
# case insensitive file systems, so the case is checked with a regular expression.
file(GLOB pattern_files "raw2bmx_opt_[Vv][Ii][Dd][Ee][Oo]_*_*-*.mxf")
set(matched_files)
foreach(pattern_file ${pattern_files})
    get_filename_component(pattern_name ${pattern_file} NAME)
    if(pattern_name MATCHES "^raw2bmx_opt_VIDEO_060A2B34[0-9A-F.]+_[0-9a-f]+(-[0-9a-f]+)+\\.mxf$")
        list(APPEND matched_files ${pattern_file})
    endif()
endforeach()
if(NOT matched_files)
    message(FATAL_ERROR "No output file matching the filename pattern 'raw2bmx_opt_{Type}_{MP_UMID}_{fp_uuid}.mxf'"
                        " with an uppercase type and material package UMID and a lowercase file package UUID:"
                        " '${pattern_files}'")
endif()
file(REMOVE ${matched_files})
