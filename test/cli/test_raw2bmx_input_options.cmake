# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# raw2bmx options that set the next input's values and the raw essence input options. The input
# options are run on an input that is not of their essence type: the run must finish without a crash
# or a sanitizer error, with exit status 0 or 1, as the parser finds no frames or the clip type does
# not support the essence type.

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

create_essence(42 3 raw2bmx_in_audio)    # 24-bit PCM, 1 channel
create_essence(7 3 raw2bmx_in_avci)      # AVC-Intra 100 1080i
create_essence(17 3 raw2bmx_in_unc)      # uncompressed SD

set(op1a ${RAW2BMX} -t op1a -f 25 -o raw2bmx_in_out.mxf)
set(avci --avci100_1080i raw2bmx_in_avci)
set(audio -q 24 --pcm raw2bmx_in_audio)

# --off and --maxlen are byte counts: negative values and a zero length are refused
run_cli(ok "--off 0" ${op1a} --off 0 ${avci})
run_cli(fail "--off -1" ${op1a} --off -1 ${avci})
run_cli(fail "--off x" ${op1a} --off x ${avci})
run_cli(ok "--maxlen 1000000000" ${op1a} --maxlen 1000000000 ${avci})
run_cli(fail "--maxlen 0" ${op1a} --maxlen 0 ${avci})
run_cli(fail "--maxlen -1" ${op1a} --maxlen -1 ${avci})

# --trk-out-start and --trk-out-end are frame offsets: negative values are refused
run_cli(ok "--trk-out-start 0" ${op1a} --trk-out-start 0 ${avci})
run_cli(fail "--trk-out-start -1" ${op1a} --trk-out-start -1 ${avci})
run_cli(ok "--trk-out-end 0" ${op1a} --trk-out-end 0 ${avci})
run_cli(fail "--trk-out-end -1" ${op1a} --trk-out-end -1 ${avci})

# --avci-guess takes 'i' or 'p'
run_cli(clean "--avci-guess i" ${op1a} --avci-guess i --avci raw2bmx_in_avci)
run_cli(clean "--avci-guess p" ${op1a} --avci-guess p --avci raw2bmx_in_avci)
run_cli(fail "--avci-guess x" ${op1a} --avci-guess x --avci raw2bmx_in_avci)

# --vc2-mode takes 0 or 1
run_cli(ok "--vc2-mode 0" ${op1a} --vc2-mode 0 ${avci})
run_cli(ok "--vc2-mode 1" ${op1a} --vc2-mode 1 ${avci})
run_cli(fail "--vc2-mode 2" ${op1a} --vc2-mode 2 ${avci})

# --wave-chunks takes a comma separated list of chunk IDs
run_cli(ok "--wave-chunks" ${op1a} --wave-chunks abc,defg ${audio})
run_cli(fail "--wave-chunks empty" ${op1a} --wave-chunks "" ${audio})

# raw essence input options: each one sets the next input's essence type and file name
set(input_options
    --avc_constr_baseline --avc_main --avc_extended --avc_high --avc_high_10 --avc_high_422
    --avc_high_444 --avc_high_10_intra --avc_high_444_intra --avc_cavlc_444
    --avid_alpha --avid_alpha_1080p --avid_alpha_720p
    --mpeg2lg_422p_ml_576i --mpeg2lg_422p_hl_1080p --mpeg2lg_422p_hl_720p
    --mpeg2lg_mp_hl_1920_1080p --mpeg2lg_mp_hl_1440_1080i --mpeg2lg_mp_hl_1440_1080p
    --mpeg2lg_mp_hl_720p --mpeg2lg_mp_h14_1080p
    --mjpeg31 --mjpeg101 --mjpeg201 --mjpeg41m --mjpeg101m --mjpeg151s
    --jxs_rgba --j2c_rgba
    --rdd36_422_proxy --rdd36_422_lt --rdd36_422_hq --rdd36_4444_xq --rdd36_4444_hq
    --vc3_1080i_1244 --vc3_720p_1258 --vc3_1080p_1259 --vc3_1080i_1260
)
foreach(option ${input_options})
    run_cli(clean "${option}" ${op1a} --dur 3 ${option} raw2bmx_in_unc)
    run_cli(clean "${option} avid" ${RAW2BMX} -t avid -f 25 -o raw2bmx_in_avid --dur 3 ${option} raw2bmx_in_unc)
    # a missing file name
    run_cli(fail "${option} without a file name" ${op1a} ${option})
endforeach()
