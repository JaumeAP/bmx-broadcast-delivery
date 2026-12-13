# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# The essence dump tools on valid, truncated and empty inputs, inputs with bytes >= 0x80 in printed
# text, and output files that can't be opened. Truncated and invalid inputs may fail, but must not
# crash.

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

set(j2c_file "${TEST_SOURCE_DIR}/../jpeg2000/image_yuv_0001.j2c")
set(jxs_file "${TEST_SOURCE_DIR}/../jpegxs/Blender_Sequence_FullHD_1920x1080_8b_422_00000.jxs")
set(missing_dir_output "tools_missing_dir/output")
file(REMOVE_RECURSE tools_missing_dir)

file(WRITE tools_empty "")

# truncated_copy(<source> <length> <destination>)
function(truncated_copy source length destination)
    configure_file("${source}" "${destination}" COPYONLY)
    run_cli(ok "truncate ${destination}" ${FILE_TRUNCATE} ${length} "${destination}")
endfunction()


# h264dump

create_essence(7 3 tools_avci100_1080i)
create_essence(8 3 tools_avci100_1080p)
truncated_copy(tools_avci100_1080i 1000 tools_avci_truncated)
run_cli(ok "h264dump AVC-Intra 1080i" ${H264DUMP} tools_avci100_1080i)
run_cli(ok "h264dump AVC-Intra 1080p" ${H264DUMP} tools_avci100_1080p)
run_cli(ok "h264dump long GOP" ${H264DUMP} "${TEST_SOURCE_DIR}/../avc_separate_fields/separate_fields_gop.h264")
run_cli(clean "h264dump truncated" ${H264DUMP} tools_avci_truncated)
run_cli(clean "h264dump empty" ${H264DUMP} tools_empty)
run_cli(fail "h264dump missing input" ${H264DUMP} tools_missing_input)


# j2cdump

truncated_copy("${j2c_file}" 100 tools_j2c_truncated)
run_cli(ok "j2cdump" ${J2CDUMP} "${j2c_file}")
run_cli(ok "j2cdump RGB" ${J2CDUMP} "${TEST_SOURCE_DIR}/../jpeg2000/image_rgb_0001.j2c")
run_cli(clean "j2cdump truncated" ${J2CDUMP} tools_j2c_truncated)
run_cli(clean "j2cdump empty" ${J2CDUMP} tools_empty)
run_cli(fail "j2cdump missing input" ${J2CDUMP} tools_missing_input)

# A codestream with a TLM marker segment and a comment with bytes >= 0x80 that are printed over more
# than one line
create_fixture(j2c_tlm_com tools_tlm_com.j2c)
run_cli(ok "j2cdump TLM and COM" ${J2CDUMP} tools_tlm_com.j2c)


# jp2extract

# a JP2 file: the signature box, a file type box and a contiguous codestream box with the codestream
create_fixture(jp2 tools_image.jp2 "${j2c_file}")
truncated_copy(tools_image.jp2 1000 tools_jp2_truncated)

# the extracted codestream is the one in the JP2 file
run_cli(ok "jp2extract" ${JP2EXTRACT} tools_image.jp2 tools_jp2extract.j2c)
run_cli(ok "jp2extract output is the codestream" ${CMAKE_COMMAND} -E compare_files tools_jp2extract.j2c "${j2c_file}")
run_cli(ok "jp2extract with header" ${JP2EXTRACT} --with-header tools_image.jp2 tools_jp2extract_header.j2c)
run_cli(ok "jp2extract start beyond" ${JP2EXTRACT} --start 1 tools_image.jp2 tools_jp2extract_none.j2c)
run_cli(clean "jp2extract truncated" ${JP2EXTRACT} tools_jp2_truncated tools_jp2extract_truncated.j2c)
run_cli(clean "jp2extract empty" ${JP2EXTRACT} tools_empty tools_jp2extract_empty.j2c)
run_cli(clean "jp2extract not a JP2 file" ${JP2EXTRACT} "${j2c_file}" tools_jp2extract_j2c.j2c)
run_cli(fail "jp2extract output can't be opened" ${JP2EXTRACT} tools_image.jp2 ${missing_dir_output})
run_cli(fail "jp2extract missing input" ${JP2EXTRACT} tools_missing_input tools_jp2extract_missing.j2c)


# rdd36dump

create_essence(55 3 tools_rdd36)
truncated_copy(tools_rdd36 100 tools_rdd36_truncated)
# the RDD-36 test essence has picture headers that the dump checks reject
run_cli(clean "rdd36dump" ${RDD36DUMP} tools_rdd36)
run_cli(clean "rdd36dump truncated" ${RDD36DUMP} tools_rdd36_truncated)
run_cli(clean "rdd36dump empty" ${RDD36DUMP} tools_empty)
run_cli(fail "rdd36dump missing input" ${RDD36DUMP} tools_missing_input)
run_cli(fail "rdd36dump missing offsets file" ${RDD36DUMP} --offsets tools_missing_offsets tools_rdd36)
# a frame identifier with bytes >= 0x80
create_fixture(rdd36_high_bytes tools_rdd36_high_bytes)
run_cli(clean "rdd36dump frame identifier bytes >= 0x80" ${RDD36DUMP} tools_rdd36_high_bytes)


# movdump

# ftyp, free and moov with a version 0 mvhd and a trak with a sample size table
create_fixture(mov tools_movie.mov)
truncated_copy(tools_movie.mov 50 tools_movie_truncated.mov)
run_cli(ok "movdump" ${MOVDUMP} tools_movie.mov)
run_cli(clean "movdump truncated" ${MOVDUMP} tools_movie_truncated.mov)
run_cli(clean "movdump empty" ${MOVDUMP} tools_empty)
run_cli(fail "movdump missing input" ${MOVDUMP} tools_missing_input)


# bmxparse

create_essence(54 3 tools_vc2)
create_essence(31 3 tools_vc3)
create_essence(11 3 tools_d10)
create_essence(2 3 tools_dv)
run_cli(ok "bmxparse avc" ${BMXPARSE} avc tools_avci100_1080i)
run_cli(ok "bmxparse vc2" ${BMXPARSE} vc2 tools_vc2)
# the test essence has no valid VC-3 frame header for the parser
run_cli(clean "bmxparse vc3" ${BMXPARSE} vc3 tools_vc3)
run_cli(ok "bmxparse m2v" ${BMXPARSE} m2v tools_d10)
# a sequence display extension with a colour description
mpeg2_frames(tools_mpeg2_display_ext 1920 1080 3 125000 130 0)
run_cli(ok "bmxparse m2v display extension" ${BMXPARSE} m2v tools_mpeg2_display_ext)
# the DV test essence has no valid frame size for the parser
run_cli(clean "bmxparse dv" ${BMXPARSE} dv tools_dv)
run_cli(ok "bmxparse rdd36" ${BMXPARSE} rdd36 tools_rdd36)
run_cli(ok "bmxparse j2c" ${BMXPARSE} j2c "${j2c_file}")
foreach(type avc dv j2c mjpeg m2v rdd36 vc2 vc3)
    run_cli(clean "bmxparse ${type} empty" ${BMXPARSE} ${type} tools_empty)
endforeach()
run_cli(clean "bmxparse truncated" ${BMXPARSE} avc tools_avci_truncated)
run_cli(fail "bmxparse missing input" ${BMXPARSE} avc tools_missing_input)
