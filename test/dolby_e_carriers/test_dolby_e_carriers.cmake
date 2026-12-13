# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# Wraps Dolby's example Dolby E carriers (frame337 test/sources/dde_wav: two-channel 48 kHz 24-bit WAVE files whose
# samples hold SMPTE ST 337 bursts) as one AES3 non-audio pair beside a PCM pair, and checks that the pair is marked
# and comes back unchanged:
#   op1a_*      raw2bmx -t op1a, the pair marked with --aes3-non-audio and the Dolby E --sound-coding
#   rdd9_*      raw2bmx -t rdd9 with MPEG-2 422P@HL 1080i video, the pair marked (RDD 9 writes no Sound Essence Coding)
#   delivery_*  the delivery script's audio profile (meta/dolby_e_delivery), tracks 3-4 marked, -e at the edit rate
# Every file must open in mxf2raw -i without a warning, and bmxtranswrap -t wave of the marked tracks only must give
# the carrier's samples byte for byte.

include("${TEST_SOURCE_DIR}/../testing.cmake")


function(run_command)
    execute_process(COMMAND ${ARGN}
        OUTPUT_QUIET
        ERROR_VARIABLE err
        RESULT_VARIABLE ret
    )
    if(NOT ret EQUAL 0)
        message(FATAL_ERROR "Command failed (${ret}): ${ARGN}\n${err}")
    endif()
endfunction()

function(expect_count file pattern expected what)
    file(READ "${file}" content HEX)
    string(REGEX MATCHALL "${pattern}" matches "${content}")
    list(LENGTH matches count)
    if(NOT count EQUAL expected)
        message(FATAL_ERROR "${file}: ${what}: ${count} found, ${expected} expected")
    endif()
endfunction()

# The bytes of a WAVE file's data chunk, as hex, assuming it is the last chunk.
function(wave_data file out_var)
    file(READ "${file}" content HEX)
    string(FIND "${content}" "64617461" at)
    if(at EQUAL -1)
        message(FATAL_ERROR "${file}: no data chunk")
    endif()
    math(EXPR at "${at} + 16")
    string(SUBSTRING "${content}" ${at} -1 data)
    set(${out_var} "${data}" PARENT_SCOPE)
endfunction()

# The marked pair, extracted to WAVE, must equal the carrier. bmx completes the last edit unit with silence, so the
# extracted data may be longer; with video the clip ends with the pictures, so it may also be shorter.
function(expect_carrier mxf disable full)
    file(REMOVE ${prefix}_pair.wav)
    run_command(${BMXTRANSWRAP} --regtest -t wave -o ${prefix}_pair.wav --disable-tracks ${disable} ${mxf})
    wave_data(${CARRIER} expected)
    wave_data(${prefix}_pair.wav actual)
    string(LENGTH "${expected}" expected_length)
    string(LENGTH "${actual}" actual_length)
    if(actual_length LESS expected_length)
        if(full)
            message(FATAL_ERROR "${mxf}: ${actual_length} hex digits of pair data, at least ${expected_length} expected")
        endif()
        set(length ${actual_length})
    else()
        set(length ${expected_length})
    endif()
    if(length EQUAL 0)
        message(FATAL_ERROR "${mxf}: no pair data")
    endif()
    string(SUBSTRING "${expected}" 0 ${length} expected)
    string(SUBSTRING "${actual}" 0 ${length} actual)
    if(NOT actual STREQUAL expected)
        message(FATAL_ERROR "${mxf}: the marked pair differs from ${CARRIER}")
    endif()
endfunction()

function(expect_clean_info mxf)
    execute_process(COMMAND ${MXF2RAW} -i ${mxf}
        OUTPUT_VARIABLE info
        ERROR_VARIABLE info_err
        RESULT_VARIABLE ret
    )
    if(NOT ret EQUAL 0 OR NOT info_err STREQUAL "")
        message(FATAL_ERROR "mxf2raw -i failed or warned (${ret}): ${info_err}")
    endif()
    string(REGEX MATCHALL "aes3_non_audio *: ${WORD_BITS}" marks "${info}")
    list(LENGTH marks num_marks)
    if(NOT num_marks EQUAL 2)
        message(FATAL_ERROR "mxf2raw lists ${num_marks} tracks marked with ${WORD_BITS} bits, 2 expected:\n${info}")
    endif()
endfunction()

# The fixed channel status of a marked track (SMPTE ST 337 6.2, EBU Tech 3250): byte 0 0x83, byte 2 the word length,
# byte 23 the CRCC.
if(WORD_BITS EQUAL 16)
    set(status_byte2 08)
    set(status_crc 30)
else()
    set(status_byte2 28)
    set(status_crc db)
endif()
string(REPEAT "00" 20 zeros)
set(status "00000001000000188300${status_byte2}${zeros}${status_crc}")
set(dolby_e_coding "urn:smpte:ul:060e2b34.04010101.04020202.03021c00")
set(dolby_e_label "060e2b34040101010402020203021c00")
set(bwf_element "060e2b34010201010d01030116[0-9a-f][0-9a-f]01[0-9a-f][0-9a-f]")
set(aes3_element "060e2b34010201010d01030116[0-9a-f][0-9a-f]03[0-9a-f][0-9a-f]")
set(prefix "${CARRIER_TEST}")

# 100 x 1920 PCM samples (4 s), longer than every carrier used, so the clip ends with the carrier.
run_command(${CREATE_TEST_ESSENCE} -t 42 -d 100 ${prefix}_pcm)

if(CARRIER_TEST MATCHES "^op1a_")
    set(mxf ${prefix}.mxf)
    file(REMOVE ${mxf})
    run_command(${RAW2BMX} --regtest -t op1a -f ${EDIT_RATE} -o ${mxf}
        -q 24 --pcm ${prefix}_pcm -q 24 --pcm ${prefix}_pcm
        --aes3-non-audio ${WORD_BITS} --sound-coding ${dolby_e_coding} --wave ${CARRIER}
    )
    expect_count(${mxf} "${status}" 2 "non-audio channel status")
    expect_count(${mxf} "3d060010${dolby_e_label}" 2 "Dolby E Sound Essence Coding")
    expect_clean_info(${mxf})
    expect_carrier(${mxf} "0,1" TRUE)

elseif(CARRIER_TEST MATCHES "^rdd9_")
    set(mxf ${prefix}.mxf)
    file(REMOVE ${mxf})
    run_command(${CREATE_TEST_ESSENCE} -t 14 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t rdd9 -f ${EDIT_RATE} -o ${mxf}
        --mpeg2lg_422p_hl_1080i ${prefix}_video
        -q 24 --pcm ${prefix}_pcm -q 24 --pcm ${prefix}_pcm
        --aes3-non-audio ${WORD_BITS} --wave ${CARRIER}
    )
    expect_count(${mxf} "${status}" 2 "non-audio channel status")
    expect_count(${mxf} "${dolby_e_label}" 0 "Sound Essence Coding in RDD 9")
    expect_clean_info(${mxf})
    # Track 0 is the picture, which the WAVE output leaves out; 1 and 2 are the PCM pair.
    expect_carrier(${mxf} "1,2" FALSE)

elseif(CARRIER_TEST MATCHES "^delivery_")
    # A four-channel WAVE: the PCM pair, then the carrier pair.
    file(REMOVE ${prefix}_four.wav ${prefix}.mxf)
    run_command(${RAW2BMX} --regtest -t wave -f ${EDIT_RATE} -o ${prefix}_four.wav
        -q 24 --pcm ${prefix}_pcm -q 24 --pcm ${prefix}_pcm --wave ${CARRIER}
    )
    run_command(sh "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh" audio -r ${RAW2BMX}
        -o ${prefix}.mxf -a ${prefix}_four.wav -f ${EDIT_RATE} -m 3-4 -b ${WORD_BITS} -e ${EDIT_RATE}
        -s ${dolby_e_coding}
    )
    expect_count(${prefix}.mxf "060e2b34010201010d01030115" 0 "picture elements")
    file(READ ${prefix}.mxf content HEX)
    string(REGEX MATCHALL "${bwf_element}" bwf "${content}")
    string(REGEX MATCHALL "${aes3_element}" aes3 "${content}")
    list(LENGTH bwf num_bwf)
    list(LENGTH aes3 num_aes3)
    if(num_bwf EQUAL 0 OR NOT num_bwf EQUAL num_aes3)
        message(FATAL_ERROR "${num_bwf} BWF and ${num_aes3} AES3 sound elements, the same non-zero count expected")
    endif()
    expect_count(${prefix}.mxf "${status}" 2 "non-audio channel status")
    expect_count(${prefix}.mxf "3d060010${dolby_e_label}" 2 "Dolby E Sound Essence Coding")
    expect_clean_info(${prefix}.mxf)
    expect_carrier(${prefix}.mxf "0,1" FALSE)

else()
    message(FATAL_ERROR "unknown test ${CARRIER_TEST}")
endif()
