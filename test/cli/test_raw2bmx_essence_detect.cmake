# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# raw2bmx essence type detection from the generic input options (--dv, --vc3, --d10, --mpeg2lg,
# --avci, --avc), empty inputs and the picture descriptor options (--afd etc.) per essence type. The
# essence type written is read back with mxf2raw.

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

set(picture_opts --afd 10 --field-dom 1 --video-line-map 21,584 --display-f2-offset 0)

# detect_essence(<create_test_essence type> <generic option> <frame rate> <expected essence type>)
function(detect_essence type option rate expected_type)
    create_essence(${type} 3 detect_${type})
    run_cli(ok "${option} type ${type}" ${RAW2BMX} -t op1a -f ${rate} -o detect_out_${type}
            ${picture_opts} ${option} detect_${type})
    expect_essence_type(detect_out_${type} ${expected_type})
endfunction()

# The DV and VC-3 test essence types have no frame headers for the parsers: the generic option
# falls back to the default essence type of the group. The crafted inputs below have the headers.

# DV
foreach(type 2 3 4 5 28)
    detect_essence(${type} --dv 25 IEC_DV_25)
endforeach()

# VC-3
foreach(type 31 32 33 34 35 36 40 49 51 52)
    detect_essence(${type} --vc3 25 VC3_1080i_1242)
endforeach()
foreach(type 37 38 39 50)
    detect_essence(${type} --vc3 50 VC3_1080i_1242)
endforeach()

# D-10
detect_essence(11 --d10 25 D10_50)
detect_essence(12 --d10 25 D10_40)
detect_essence(13 --d10 25 D10_30)

# MPEG-2 Long GOP: the progressive test essence types don't set the progressive_sequence flag
detect_essence(14 --mpeg2lg 25 MPEG_2_Long_GOP_422P_HL_1080i)
detect_essence(15 --mpeg2lg 25 MPEG_2_Long_GOP_MP_H14_1080i)
detect_essence(16 --mpeg2lg 25 MPEG_2_Long_GOP_MP_HL_1920_1080i)
detect_essence(21 --mpeg2lg 25 MPEG_2_Long_GOP_422P_HL_1080i)
detect_essence(22 --mpeg2lg 25 MPEG_2_Long_GOP_MP_H14_1080i)
detect_essence(23 --mpeg2lg 25 MPEG_2_Long_GOP_MP_HL_1920_1080i)
detect_essence(24 --mpeg2lg 25 MPEG_2_Long_GOP_MP_HL_1440_1080i)
detect_essence(25 --mpeg2lg 25 MPEG_2_Long_GOP_MP_HL_1440_1080i)

# AVC-Intra and AVC
detect_essence(7 --avci 25 AVCI_100_1080i)
detect_essence(8 --avc 25 AVC_High_422_Intra)

# no frame rate in the AVC-Intra and AVC bitstreams: the default frame rate is used
run_cli(ok "--avci without a frame rate" ${RAW2BMX} -t op1a -o detect_out_avci_rate --avci detect_7)
expect_essence_type(detect_out_avci_rate AVCI_100_1080i)
expect_info_item(detect_out_avci_rate edit_rate 25/1)
# an AVC essence type option that doesn't match the bitstream
run_cli(clean "--avc_baseline for a high profile stream" ${RAW2BMX} -t op1a -o detect_out_avc_mismatch
        --avc_baseline "${TEST_SOURCE_DIR}/../avc_separate_fields/separate_fields_gop.h264")

# default AVC-Intra header data read from a file, and an offset beyond the end of the file
run_cli(ok "--avcihead" ${RAW2BMX} -t op1a -f 25 -o detect_out_avcihead --avcihead all detect_7 0
        --track-num 3 --avci100_1080i detect_7)
expect_essence_type(detect_out_avcihead AVCI_100_1080i)
run_cli(fail "--avcihead offset beyond end" ${RAW2BMX} -t op1a -f 25 -o detect_out_avcihead_beyond
        --avcihead 0 detect_7 999999999 --avci100_1080i detect_7)

# VC-2
detect_essence(54 --vc2 25 VC2)

# RDD-36
create_essence(55 3 detect_55)
run_cli(ok "--rdd36_422" ${RAW2BMX} -t op1a -f 25 -o detect_out_55 ${picture_opts} --rdd36-opaque
        --rdd36_422 detect_55)
expect_essence_type(detect_out_55 RDD36_422)

# uncompressed and Avid 10-bit uncompressed
set(unc_options_17 --unc)
set(unc_options_18 --unc_1080i)
set(unc_options_19 --unc_1080p)
set(unc_type_17 SD)
set(unc_type_18 HD_1080i)
set(unc_type_19 HD_1080p)
foreach(type 17 18 19)
    create_essence(${type} 3 detect_${type})
    run_cli(ok "${unc_options_${type}} type ${type}" ${RAW2BMX} -t op1a -f 25 -o detect_out_${type} ${picture_opts}
            ${unc_options_${type}} detect_${type})
    expect_essence_type(detect_out_${type} Unc_${unc_type_${type}})
    run_cli(ok "avid 10-bit ${unc_options_${type}} type ${type}" ${RAW2BMX} -t avid -f 25 -o detect_avid_${type}
            -c 10 ${unc_options_${type}} detect_${type})
    expect_essence_type(detect_avid_${type}_v1.mxf Avid_10b_Unc_${unc_type_${type}})
endforeach()
create_essence(20 3 detect_20)
run_cli(ok "avid 10-bit --unc type 20" ${RAW2BMX} -t avid -f 50 -o detect_avid_20 -c 10 --unc_720p detect_20)
expect_essence_type(detect_avid_20_v1.mxf Avid_10b_Unc_HD_720p)

# Avid alpha
create_essence(41 3 detect_41)
run_cli(ok "--avid_alpha_1080i" ${RAW2BMX} -t avid -f 25 -o detect_avid_41 ${picture_opts} --height 1080
        --avid_alpha_1080i detect_41)
expect_essence_type(detect_avid_41_v1.mxf Avid_Unc_Alpha_HD_1080i)

# JPEG 2000 and JPEG XS
run_cli(ok "--j2c_cdci" ${RAW2BMX} -t op1a -f 25 -o detect_out_j2c ${picture_opts}
        --j2c_cdci "${TEST_SOURCE_DIR}/../jpeg2000/image_yuv_0001.j2c")
expect_essence_type(detect_out_j2c JPEG2000_CDCI)
run_cli(ok "--jxs_cdci" ${RAW2BMX} -t op1a -f 25 -o detect_out_jxs ${picture_opts}
        --jxs_cdci "${TEST_SOURCE_DIR}/../jpegxs/Blender_Sequence_FullHD_1920x1080_8b_444_0000.jxs")
expect_essence_type(detect_out_jxs JPEGXS_CDCI)

# D-10 with the bitstream aspect ratio set
run_cli(ok "--bsar" ${RAW2BMX} -t op1a -f 25 -o detect_out_bsar -a 4:3 --bsar --d10_50 detect_11)
expect_essence_type(detect_out_bsar D10_50)
expect_info_item(detect_out_bsar aspect_ratio 4/3)

# empty inputs default to an essence type of the group
file(WRITE detect_empty "")
set(empty_type_--dv IEC_DV_25)
set(empty_type_--vc3 VC3_1080i_1242)
set(empty_type_--d10 D10_50)
set(empty_type_--mpeg2lg MPEG_2_Long_GOP_422P_HL_1080i)
set(empty_type_--avc AVC_High_422)
foreach(option --dv --vc3 --d10 --mpeg2lg --avc)
    run_cli(ok "empty ${option}" ${RAW2BMX} -t op1a -f 25 -o detect_out_empty${option} ${option} detect_empty)
    expect_essence_type(detect_out_empty${option} ${empty_type_${option}})
endforeach()
foreach(option --avci --vc2)
    run_cli(clean "empty ${option}" ${RAW2BMX} -t op1a -f 25 -o detect_out_empty${option} ${option} detect_empty)
endforeach()


# Inputs with the headers the parsers read: the test essence types don't have them

# DV: the section ids, the first channel flag, the APT, the VS pack STYPE and 50 Hz flag, and the
# VSC pack display mode in the first DIF sequence of each frame
# dv_frames(<filename> <frame size> <apt> <stype byte> <display byte>)
function(dv_frames filename frame_size apt stype display)
    create_fixture(dv ${filename} ${frame_size} ${apt} ${stype} ${display})
endfunction()

dv_frames(dv_iec25 144000 0x00 0x20 0x02)
dv_frames(dv_based25 144000 0x01 0x20 0x00)
dv_frames(dv_50 288000 0x01 0x24 0x02)
dv_frames(dv_100_1080i 576000 0x01 0x34 0x02)
dv_frames(dv_100_720p 288000 0x01 0x38 0x07)
dv_frames(dv_100_1080i_60 480000 0x01 0x14 0x02)
run_cli(ok "--dv IEC DV25" ${RAW2BMX} -t op1a -o crafted_dv_iec25 --afd 10 --dv dv_iec25)
expect_essence_type(crafted_dv_iec25 IEC_DV_25)
run_cli(ok "--dv DV-based DV25" ${RAW2BMX} -t avid -o crafted_avid_dv_based25 --dv dv_based25)
expect_essence_type(crafted_avid_dv_based25_v1.mxf DV_Based_DV_25)
run_cli(ok "--dv DV50" ${RAW2BMX} -t op1a -o crafted_dv_50 --afd 10 --dv dv_50)
expect_essence_type(crafted_dv_50 DV_50)
run_cli(ok "--dv DV100 1080i" ${RAW2BMX} -t op1a -o crafted_dv_100_1080i --afd 10 --dv dv_100_1080i)
expect_essence_type(crafted_dv_100_1080i DV_100_1080i)
run_cli(ok "--dv DV100 720p" ${RAW2BMX} -t op1a -o crafted_dv_100_720p --afd 10 --dv dv_100_720p)
expect_essence_type(crafted_dv_100_720p DV_100_720p)
run_cli(ok "--dv DV100 1080i 60 Hz" ${RAW2BMX} -t op1a -o crafted_dv_100_1080i_60 --dv dv_100_1080i_60)
expect_essence_type(crafted_dv_100_1080i_60 DV_100_1080i)

# VC-3: the header prefix, the frame width, the sample bit depth and the compression id
# <compression id> <frame size> <width> <bit depth bits> <frame rate> <essence type>
set(vc3_params
    "1235 917504 1920 2 25 VC3_1080p_1235"
    "1237 606208 1920 1 25 VC3_1080p_1237"
    "1238 917504 1920 1 25 VC3_1080p_1238"
    "1241 917504 1920 2 25 VC3_1080i_1241"
    "1242 606208 1920 1 25 VC3_1080i_1242"
    "1243 917504 1920 1 25 VC3_1080i_1243"
    "1244 606208 1920 1 25 VC3_1080i_1244"
    "1250 458752 1280 2 50 VC3_720p_1250"
    "1251 458752 1280 1 50 VC3_720p_1251"
    "1252 303104 1280 1 50 VC3_720p_1252"
    "1253 188416 1920 1 25 VC3_1080p_1253"
    "1258 212992 1280 1 50 VC3_720p_1258"
    "1259 417792 1920 1 25 VC3_1080p_1259"
    "1260 417792 1920 1 25 VC3_1080i_1260"
    # thin rasters with their own samples per line (SMPTE ST 2019-1 Table C.1)
    "1244 606208 1440 1 25 VC3_1080i_1244"
    "1258 212992 960 1 50 VC3_720p_1258"
    "1259 417792 1440 1 25 VC3_1080p_1259"
    "1260 417792 1440 1 25 VC3_1080i_1260"
)
foreach(params ${vc3_params})
    separate_arguments(params)
    list(GET params 0 compression_id)
    list(GET params 1 frame_size)
    list(GET params 2 width)
    list(GET params 3 depth_bits)
    list(GET params 4 rate)
    list(GET params 5 essence_type)
    create_fixture(vc3 vc3_${compression_id} ${compression_id} ${frame_size} ${width} ${depth_bits})
    run_cli(ok "--vc3 ${compression_id}" ${RAW2BMX} -t op1a -f ${rate} -o crafted_vc3 --vc3 vc3_${compression_id})
    expect_essence_type(crafted_vc3 ${essence_type})
    file(REMOVE vc3_${compression_id})
endforeach()
create_fixture(vc3 vc3_width 1244 606208 1280 1)
run_cli(fail "--vc3 1244 with 1280 samples per line" ${RAW2BMX} -t op1a -f 25 -o crafted_vc3_width --vc3 vc3_width)
file(REMOVE vc3_width)

# D-10 bit rates in 400 bit/s units
set(d10_type_75000 D10_30)
set(d10_type_100000 D10_40)
set(d10_type_125000 D10_50)
foreach(bit_rate 75000 100000 125000)
    mpeg2_frames(d10_${bit_rate} 720 608 3 ${bit_rate} 133 0)
    run_cli(ok "--d10 bit rate ${bit_rate}" ${RAW2BMX} -t op1a -o crafted_d10 --d10 d10_${bit_rate})
    expect_essence_type(crafted_d10 ${d10_type_${bit_rate}})
    run_cli(ok "--d10 fixed frame size bit rate ${bit_rate}" ${RAW2BMX} -t op1a -o crafted_d10_fixed
            --fixed-size --d10 d10_${bit_rate})
    expect_essence_type(crafted_d10_fixed ${d10_type_${bit_rate}})
endforeach()
mpeg2_frames(d10_unknown 720 608 3 1000 133 0)
run_cli(fail "--d10 unknown bit rate" ${RAW2BMX} -t op1a -o crafted_d10_unknown --d10 d10_unknown)

# MPEG-2 Long GOP: profile and level values 0x82 (422P@HL), 0x85 (422P@ML), 0x44 (MP@HL), 0x46 (MP@H-14)
# and 0x48 (MP@ML)
# <width> <height> <frame rate code> <profile and level> <progressive> [<essence type>]
set(mpeg2lg_ok
    "1920 1080 3 130 1 MPEG_2_Long_GOP_422P_HL_1080p"
    "1920 1080 3 68 1 MPEG_2_Long_GOP_MP_HL_1920_1080p"
    "1440 1080 3 68 1 MPEG_2_Long_GOP_MP_HL_1440_1080p"
    "1440 1080 3 70 1 MPEG_2_Long_GOP_MP_H14_1080p"
    "1280 720 6 130 1 MPEG_2_Long_GOP_422P_HL_720p"
    "1280 720 6 68 1 MPEG_2_Long_GOP_MP_HL_720p"
    "1920 1080 3 130 0 MPEG_2_Long_GOP_422P_HL_1080i"
    "1920 1080 3 68 0 MPEG_2_Long_GOP_MP_HL_1920_1080i"
    "1440 1080 3 68 0 MPEG_2_Long_GOP_MP_HL_1440_1080i"
    "1440 1080 3 70 0 MPEG_2_Long_GOP_MP_H14_1080i"
    "720 576 3 133 0 MPEG_2_Long_GOP_422P_ML_576i"
    "720 576 3 72 0 MPEG_2_Long_GOP_MP_ML_576i"
)
set(mpeg2lg_fail
    "1920 576 3 130 1"
    "1920 1080 3 72 1"
    "1440 1080 3 130 1"
    "1280 720 6 72 1"
    "1000 1080 3 130 1"
    "1920 720 3 130 0"
    "1920 1080 3 72 0"
    "1440 1080 3 130 0"
    "720 576 3 130 0"
    "1000 1080 3 130 0"
)
foreach(expected ok fail)
    foreach(params ${mpeg2lg_${expected}})
        separate_arguments(params)
        list(GET params 0 width)
        list(GET params 1 height)
        list(GET params 2 frame_rate_code)
        list(GET params 3 profile_level)
        list(GET params 4 progressive)
        mpeg2_frames(mpeg2lg_input ${width} ${height} ${frame_rate_code} 125000 ${profile_level} ${progressive})
        file(REMOVE crafted_mpeg2lg)
        run_cli(${expected} "--mpeg2lg ${params}" ${RAW2BMX} -t op1a -o crafted_mpeg2lg --mpeg2lg mpeg2lg_input)
        if(expected STREQUAL "ok")
            list(GET params 5 essence_type)
            expect_essence_type(crafted_mpeg2lg ${essence_type})
        endif()
    endforeach()
endforeach()
