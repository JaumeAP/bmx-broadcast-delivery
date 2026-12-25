# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# raw2bmx --iab: Immersive Audio Bitstream, frame wrapped in OP-1A (SMPTE RDD 60) and clip wrapped in an IMF Track File
# (SMPTE ST 2067-201). The input is written by create_test_iab.py, so the expected values below come from its arguments and from the code tables of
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

# expect_message(<exit status> <description> <message regex> <command> [<args>...])
#   The command exits with the status and gives the message: an exit status alone would pass for any other failure.
function(expect_message status description regex)
    execute_process(COMMAND ${ARGN} OUTPUT_VARIABLE output ERROR_VARIABLE error_output RESULT_VARIABLE ret)
    check_sanitizer_output("${description}" "${error_output}")
    if(NOT ret STREQUAL status)
        message(FATAL_ERROR "${description}: exit status '${ret}', expected ${status}\nCommand: ${ARGN}\n${error_output}")
    endif()
    if(NOT "${output}${error_output}" MATCHES "${regex}")
        message(FATAL_ERROR "${description}: no message matching '${regex}'\nCommand: ${ARGN}\n${output}${error_output}")
    endif()
endfunction()

# expect_refused(<description> <message regex> <command> [<args>...]): expect_message with exit status 1
function(expect_refused description regex)
    expect_message(1 "${description}" "${regex}" ${ARGN})
endfunction()

# expect_checked(<description> <mxf filename> <text> [<text>...])
#   The SMPTE checker passes the file and its output has every text.
function(expect_checked description filename)
    execute_process(COMMAND ${PYTHON3} ${SMPTE_CHECK} ${filename}
        OUTPUT_VARIABLE output ERROR_VARIABLE error_output RESULT_VARIABLE ret)
    if(NOT ret STREQUAL "0")
        message(FATAL_ERROR "${description}: exit status '${ret}', expected 0\n${output}${error_output}")
    endif()
    foreach(text ${ARGN})
        string(FIND "${output}" "${text}" index)
        if(index LESS 0)
            message(FATAL_ERROR "${description}: the checker output lacks '${text}'\n${output}")
        endif()
    endforeach()
endfunction()

# expect_rdd60_checked(<description> <mxf filename> <IAFrame count of each IAB track>), expect_imf_checked(...)
#   The rules of RDD 60, or of ST 2067-201, ran on the file and read the frames.
function(expect_rdd60_checked description filename frame_count)
    expect_checked("${description}" ${filename} "SMPTE RDD 60 applies" "rdd60:bitstream: ${frame_count} IAFrames read")
endfunction()
function(expect_imf_checked description filename frame_count)
    expect_checked("${description}" ${filename} "ST 2067-201 applies"
                   "2067-201:bitstream: ${frame_count} IAFrames read")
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

# frame wrapped in plain OP-1A, clip wrapped in an IMF Track File, and in no other clip type
set(imf_only "IAB essence is clip wrapped, on its own, in an IMF Track File")
expect_refused("--iab --clip-wrap" "${imf_only}" ${RAW2BMX} -t op1a --clip-wrap -o iab_clip.mxf --iab iab_24)
foreach(clip_type as11op1a as02 rdd9 d10 avid wave)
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


# IMF Track File (SMPTE ST 2067-201): all IAFrames in one clip-wrapped element

# wrap_imf_iab(<name> <frame count> <edit rate> <sampling rate> <duration> [<create_test_iab.py args>...])
function(wrap_imf_iab name frame_count edit_rate sampling_rate duration)
    run_cli(ok "create ${name}" ${create_iab} --frames ${frame_count} ${ARGN} iab_${name})
    run_cli(ok "raw2bmx -t imf --iab ${name}" ${RAW2BMX} -t imf -o iab_${name}.mxf --iab iab_${name})
    expect_essence_type(iab_${name}.mxf IAB)
    expect_info_item(iab_${name}.mxf ec_label urn:smpte:ul:060e2b34.0401010d.0d010301.021d0101)    # Table 5
    expect_info_item(iab_${name}.mxf frame_wrapped false)
    expect_info_item(iab_${name}.mxf edit_rate ${edit_rate})
    expect_info_item(iab_${name}.mxf sampling_rate ${sampling_rate})
    expect_info_item(iab_${name}.mxf bits_per_sample 24)
    expect_info_item(iab_${name}.mxf channel_count 0)
    expect_info_item(iab_${name}.mxf duration "${duration}")
    run_cli(ok "extract ${name}" ${MXF2RAW} --ess-out iab_${name}_ext iab_${name}.mxf)
    compare_files(same "round trip ${name}" iab_${name} iab_${name}_ext_a0.raw)
    expect_imf_checked("SMPTE check ${name}" iab_${name}.mxf ${frame_count})
endfunction()

wrap_imf_iab(imf 5 24/1 48000/1 "00:00:00:05 (count='5')")
wrap_imf_iab(imf_one 1 24/1 48000/1 "00:00:00:01 (count='1')")
wrap_imf_iab(imf_many 60 25/1 48000/1 "00:00:02:10 (count='60')" --frame-rate-code 1)
wrap_imf_iab(imf_objects 5 48/1 96000/1 "00:00:00:05 (count='5')" --frame-rate-code 3 --sample-rate-code 1 --objects 3)
wrap_imf_iab(imf_23976 5 24000/1001 48000/1 "00:00:00:05 (count='5')" --frame-rate-code 9 --channels 6)

# one frame in the middle, found with the index table: the IAFrames have different sizes
run_cli(ok "extract one frame" ${MXF2RAW} --start 2 --dur 1 --ess-out iab_imf_third iab_imf.mxf)
run_cli(ok "create two frames" ${create_iab} --frames 2 iab_first_2)
run_cli(ok "create three frames" ${create_iab} --frames 3 iab_first_3)
file(READ iab_first_2 first_2 HEX)
file(READ iab_first_3 first_3 HEX)
file(READ iab_imf_third_a0.raw third HEX)
if(NOT "${first_2}${third}" STREQUAL "${first_3}" OR third STREQUAL "")
    message(FATAL_ERROR "the third edit unit of iab_imf.mxf is not the third IAFrame of the input")
endif()

# the properties of the IAB Soundfield label, as UTF-16 text in the header metadata
file(WRITE iab_labels.txt "0\nIAB, lang=ca, title=Titol, title_version=V7, content=PRM, use_class=FCMP\n")
run_cli(ok "-t imf --iab with a label file" ${RAW2BMX} -t imf --track-mca-labels imf iab_labels.txt -o iab_labels.mxf
        --iab iab_imf)
expect_imf_checked("SMPTE check labels" iab_labels.mxf 5)
file(READ iab_labels.mxf labels_hex LIMIT 30000 HEX)
file(READ iab_imf.mxf no_labels_hex LIMIT 30000 HEX)
foreach(text 005400690074006f006c 00560037 00500052004d 00460043004d0050)    # "Titol", "V7", "PRM", "FCMP"
    if(NOT labels_hex MATCHES ${text} OR no_labels_hex MATCHES ${text})
        message(FATAL_ERROR "the IAB label property ${text} is not only in the file written with the label file")
    endif()
endforeach()
file(WRITE iab_labels_bad.txt "0\nIAB, lang=ca\nchL, chan=0\nsg51\n")
expect_refused("IAB label beside a channel label" "The 'IAB' label must be the only label of its track"
               ${RAW2BMX} -t imf --track-mca-labels imf iab_labels_bad.txt -o iab_labels_bad.mxf --iab iab_imf)
file(WRITE iab_labels_bad.txt "0\nchL, chan=0\nIAB\n")
expect_refused("IAB label after a channel label" "The 'IAB' label must be the only label of its track"
               ${RAW2BMX} -t imf --track-mca-labels imf iab_labels_bad.txt -o iab_labels_bad.mxf --iab iab_imf)
file(WRITE iab_labels_bad.txt "0\nIAB, chan=0\n")
expect_refused("IAB label with a channel" "The 'IAB' label has no 'chan', 'chunk_id', 'id' or 'repeat' property"
               ${RAW2BMX} -t imf --track-mca-labels imf iab_labels_bad.txt -o iab_labels_bad.mxf --iab iab_imf)
file(WRITE iab_labels_bad.txt "1\nIAB\n")
expect_refused("IAB label of another track" "IAB \\(only\\) output track index 1 does not exist"
               ${RAW2BMX} -t imf --track-mca-labels imf iab_labels_bad.txt -o iab_labels_bad.mxf --iab iab_imf)
expect_refused("IAB label in a frame-wrapped file" "IAB \\(only\\) output track index 0 does not exist"
               ${RAW2BMX} -t op1a --track-mca-labels imf iab_labels.txt -o iab_labels_bad.mxf --iab iab_imf)

file(WRITE iab_labels_bad.txt "0\nIAB, id=iab1\n")
expect_refused("IAB label with an id" "The 'IAB' label has no 'chan', 'chunk_id', 'id' or 'repeat' property"
               ${RAW2BMX} -t imf --track-mca-labels imf iab_labels_bad.txt -o iab_labels_bad.mxf --iab iab_imf)

# the reader also takes index offsets that do not count the KL (SMPTE ST 377-1 11.1.4), and says so without an index
get_filename_component(smpte_check_dir ${SMPTE_CHECK} DIRECTORY)
set(edit_index ${PYTHON3} "${TEST_SOURCE_DIR}/edit_iab_index.py" ${smpte_check_dir})
run_cli(ok "index offsets without the KL" ${edit_index} exclude-kl iab_imf.mxf iab_st377.mxf)
run_cli(ok "extract with index offsets without the KL" ${MXF2RAW} --ess-out iab_st377_ext iab_st377.mxf)
compare_files(same "round trip with index offsets without the KL" iab_imf iab_st377_ext_a0.raw)
run_cli(ok "remove the index" ${edit_index} remove iab_imf.mxf iab_no_index.mxf)
# mxf2raw exits with status 0 after a read error (docs/imf_audio_track_files.md)
expect_message(0 "extract without an index" "can't be read without an index table"
               ${MXF2RAW} --ess-out iab_no_index_ext iab_no_index.mxf)
expect_refused("SMPTE check without an index" "no readable index table, shall be complete"
               ${PYTHON3} ${SMPTE_CHECK} iab_no_index.mxf)
# ST 2067-201 5.5: a single Sound Element
run_cli(ok "split the element" ${edit_index} two-elements iab_imf.mxf iab_two_elements.mxf)
expect_refused("SMPTE check with two elements" "2 Generic Container elements, shall be a single IAB Sound Element"
               ${PYTHON3} ${SMPTE_CHECK} iab_two_elements.mxf)

# an input without a frame makes no file that claims to follow ST 2067-201
file(WRITE iab_empty "")
expect_refused("-t imf --iab with an empty input" "has no complete IAFrame"
               ${RAW2BMX} -t imf -o iab_empty.mxf --iab iab_empty)

# what ST 2098-2 allows and ST 2067-201 5.6 does not: written frame wrapped, refused in an IMF Track File
set(message_dlc "has an AudioDataDLC element")
set(message_bed-remap "at position 2 has child elements in the BedDefinition with MetaID 1")
set(message_bed-change "at position 2 has other BedDefinition elements than the first frame")
set(message_use-case "has a conditional BedDefinition with UseCase 0x01")
set(message_object-change "of the ObjectDefinition with MetaID 10")
foreach(fault dlc bed-remap bed-change use-case object-change)
    run_cli(ok "create ${fault}" ${create_iab} --objects 2 --fault ${fault} iab_${fault})
    run_cli(ok "raw2bmx -t op1a --iab ${fault}" ${RAW2BMX} -t op1a -o iab_${fault}.mxf --iab iab_${fault})
    expect_refused("raw2bmx -t imf --iab ${fault}" "${message_${fault}}"
                   ${RAW2BMX} -t imf -o iab_imf_${fault}.mxf --iab iab_${fault})
endforeach()
expect_refused("-t imf --iab with 16 bits" "requires 24" ${RAW2BMX} -t imf -o iab_imf_16.mxf --iab iab_25_16bit)

# the IAB track is the only track of the file
expect_refused("-t imf --iab with picture" "${imf_only}"
               ${RAW2BMX} -t imf -f 25 -o iab_imf_mix.mxf --avci100_1080i iab_avci --iab iab_imf_many)
set(one_track "OP-1A clip wrapping only supported for a single sound track")
expect_refused("-t imf with two --iab" "${one_track}" ${RAW2BMX} -t imf -o iab_imf_two.mxf --iab iab_imf --iab iab_imf)
expect_refused("-t imf --iab with PCM" "${one_track}"
               ${RAW2BMX} -t imf -f 24 -o iab_imf_pcm.mxf --iab iab_imf -q 24 --pcm iab_pcm)

# the IAB Essence Descriptor is enough to recognise the IAB, whatever its container label: no byte of the first IAFrame
# is lost
set(edit_header ${PYTHON3} "${TEST_SOURCE_DIR}/edit_mxf_header.py" ${smpte_check_dir})
run_cli(ok "Wave container label" ${edit_header} wave-label iab_imf.mxf iab_wave_label.mxf)
expect_message(0 "extract with a Wave container label" "Essence Container label that is not for IAB"
               ${MXF2RAW} --ess-out iab_wave_label_ext iab_wave_label.mxf)
expect_essence_type(iab_wave_label.mxf IAB)
compare_files(same "round trip with a Wave container label" iab_imf iab_wave_label_ext_a0.raw)

execute_process(COMMAND ${MXF2RAW} iab_imf.mxf OUTPUT_VARIABLE output ERROR_VARIABLE error_output)
if("${output}${error_output}" MATCHES "label that is not for IAB")
    message(FATAL_ERROR "the IAB container label is reported as another\n${output}${error_output}")
endif()

# a text object that is only in the File Package is named, not dropped without a word
file(WRITE iab_text.xml "<?xml version=\"1.0\" encoding=\"UTF-8\"?><a xmlns=\"urn:bmx:test\">text</a>")
run_cli(ok "IAB with embedded XML" ${RAW2BMX} -t op1a -o iab_text.mxf --embed-xml iab_text.xml --iab iab_24)
run_cli(ok "text object in the File Package" ${edit_header} text-in-file-package iab_text.mxf iab_text_file.mxf)
set(text_message "Text object 'urn:bmx:test' is in a File Package only and is not read")
expect_message(0 "read a text object of the File Package" "${text_message}" ${MXF2RAW} iab_text_file.mxf)
execute_process(COMMAND ${MXF2RAW} iab_text.mxf OUTPUT_VARIABLE output ERROR_VARIABLE error_output)
if("${output}${error_output}" MATCHES "is in a File Package only")
    message(FATAL_ERROR "a text object of the Material Package is reported as not read\n${output}${error_output}")
endif()
run_cli(ok "File Package track without its Sequence" ${edit_header} broken-sequence iab_text_file.mxf iab_text_broken.mxf)
expect_message(0 "read a File Package track without its Sequence" "Failed to read a Static Track of a File Package"
               ${MXF2RAW} iab_text_broken.mxf)

# only clip-wrapped IAB may start at another Stream Offset than 0: in other files that is a damaged index table, and
# nothing is read from the wrong place. The reader stops at an assertion, which ends the process in a Debug build, so
# any exit status but 0 is right; not on Windows, where a Debug build shows a dialog instead.
if(NOT WIN32)
    run_cli(ok "create MPEG-2" ${CREATE_TEST_ESSENCE} -t 14 -d 5 m2v_index)
    run_cli(ok "raw2bmx MPEG-2" ${RAW2BMX} -t op1a -f 25 -o m2v_index.mxf --mpeg2lg_422p_hl_1080i m2v_index)
    run_cli(ok "damage the index table" ${edit_header} first-index-offset m2v_index.mxf m2v_index_damaged.mxf)
    file(REMOVE m2v_index_out_v0.raw)
    execute_process(COMMAND ${MXF2RAW} --ess-out m2v_index_out m2v_index_damaged.mxf OUTPUT_VARIABLE output
                    ERROR_VARIABLE error_output RESULT_VARIABLE ret)
    check_sanitizer_output("damaged first index entry" "${error_output}")
    set(extracted_size 0)
    if(EXISTS "${CMAKE_CURRENT_BINARY_DIR}/m2v_index_out_v0.raw")
        file(SIZE m2v_index_out_v0.raw extracted_size)
    endif()
    if(ret STREQUAL "0" OR NOT "${output}${error_output}" MATCHES "cp_file_position == mFilePosition" OR
       NOT extracted_size EQUAL 0)
        message(FATAL_ERROR "damaged first index entry: exit status '${ret}', ${extracted_size} bytes read\n"
                            "${output}${error_output}")
    endif()
endif()

# a file without IAB is read as before: the File Package text objects are neither read nor reported
run_cli(ok "PCM with embedded XML" ${RAW2BMX} -t op1a -o pcm_text.mxf --embed-xml iab_text.xml -q 24 --pcm iab_24)
foreach(edit text-in-file-package broken-sequence)
    if(edit STREQUAL "broken-sequence")
        run_cli(ok "PCM ${edit}" ${edit_header} ${edit} pcm_text-in-file-package.mxf pcm_${edit}.mxf)
    else()
        run_cli(ok "PCM ${edit}" ${edit_header} ${edit} pcm_text.mxf pcm_${edit}.mxf)
    endif()
    execute_process(COMMAND ${MXF2RAW} pcm_${edit}.mxf OUTPUT_VARIABLE output ERROR_VARIABLE error_output
                    RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0 OR "${output}${error_output}" MATCHES "File Package")
        message(FATAL_ERROR "PCM ${edit}: the reader looks at the File Package text\n${output}${error_output}")
    endif()
endforeach()
