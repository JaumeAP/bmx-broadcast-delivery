# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# mxf2raw output files that can't be opened

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

# a timed text track with 2 ancillary resources: the resource output file names are directories
run_cli(ok "create timed text input" ${RAW2BMX} -t op1a -f 25 --dur 3 -o mxf2raw_out_tt.mxf
        --tt "${TEST_SOURCE_DIR}/../timed_text/manifest_2.txt")
run_cli(ok "timed text output" ${MXF2RAW} --ess-out mxf2raw_out_ok mxf2raw_out_tt.mxf)
file(REMOVE_RECURSE mxf2raw_out_fail_d0_12.raw)
file(MAKE_DIRECTORY mxf2raw_out_fail_d0_12.raw)
run_cli(fail "timed text ancillary resource output can't be opened" ${MXF2RAW} --ess-out mxf2raw_out_fail
        mxf2raw_out_tt.mxf)
file(REMOVE_RECURSE mxf2raw_out_fail_d0_12.raw)

# the essence output file can't be opened
run_cli(fail "essence output can't be opened" ${MXF2RAW} --ess-out mxf2raw_missing_dir/out mxf2raw_out_tt.mxf)

# the VBI data manifest extracted from the first frames, from a complete and a truncated file
create_essence(7 3 mxf2raw_out_avci)
create_essence(44 3 mxf2raw_out_vbi)
run_cli(ok "create VBI input" ${RAW2BMX} -t op1a -f 25 -o mxf2raw_out_st436.mxf
        --avci100_1080i mxf2raw_out_avci --vbi-const 24 --vbi mxf2raw_out_vbi)
run_cli(ok "ST 436 manifests" ${MXF2RAW} --info --st436-mf 3 mxf2raw_out_st436.mxf)
# file(SIZE) needs CMake 3.14
if(CMAKE_VERSION VERSION_GREATER_EQUAL 3.14)
    file(SIZE mxf2raw_out_st436.mxf st436_size)
    math(EXPR truncated_size "${st436_size} / 2")
    configure_file(mxf2raw_out_st436.mxf mxf2raw_out_st436_truncated.mxf COPYONLY)
    run_cli(ok "truncate" ${FILE_TRUNCATE} ${truncated_size} mxf2raw_out_st436_truncated.mxf)
    run_cli(clean "ST 436 manifests truncated" ${MXF2RAW} --info --st436-mf 3 mxf2raw_out_st436_truncated.mxf)
endif()

# a single pass file: the header partition is incomplete and the header metadata is read from the footer
run_cli(ok "create single pass input" ${RAW2BMX} -t op1a -f 25 --single-pass -o mxf2raw_out_single_pass.mxf
        --avci100_1080i mxf2raw_out_avci)
run_cli(ok "single pass info" ${MXF2RAW} --info mxf2raw_out_single_pass.mxf)

# a sequence of files that passes through midnight, given in reverse order; the 2nd file has no audio
# track and the audio track is removed from the sequence
create_essence(42 3 mxf2raw_out_audio)
run_cli(ok "create before midnight" ${RAW2BMX} -t op1a -f 25 -y 23:59:59:22 -o mxf2raw_out_seq_1.mxf
        --avci100_1080i mxf2raw_out_avci -q 24 --pcm mxf2raw_out_audio)
run_cli(ok "create after midnight" ${RAW2BMX} -t op1a -f 25 -y 00:00:00:00 -o mxf2raw_out_seq_2.mxf
        --avci100_1080i mxf2raw_out_avci)
run_cli(ok "sequence through midnight" ${MXF2RAW} --info mxf2raw_out_seq_2.mxf mxf2raw_out_seq_1.mxf)

# BBC Archive Preservation (APP) file CRC-32 and timecode outputs
if(TEST_WRITE_ARCHIVE_MXF)
    run_cli(ok "create APP file" ${TEST_WRITE_ARCHIVE_MXF} --regtest --num-audio 2 --format 1080i25 --16by9
            --crc32 3 mxf2raw_out_app.mxf)
    run_cli(ok "APP outputs" ${MXF2RAW} --app --app-events dptv --app-crc32 mxf2raw_out_crc32.txt
            --app-tc mxf2raw_out_tc.txt --check-app-crc32 mxf2raw_out_app.mxf)
    file(STRINGS mxf2raw_out_crc32.txt crc32_lines)
    list(LENGTH crc32_lines crc32_line_count)
    if(NOT crc32_line_count EQUAL 3)
        message(FATAL_ERROR "APP CRC-32 output has ${crc32_line_count} lines, expected 3")
    endif()
    file(STRINGS mxf2raw_out_tc.txt tc_lines)
    list(LENGTH tc_lines tc_line_count)
    if(NOT tc_line_count EQUAL 3)
        message(FATAL_ERROR "APP timecode output has ${tc_line_count} lines, expected 3")
    endif()
endif()
