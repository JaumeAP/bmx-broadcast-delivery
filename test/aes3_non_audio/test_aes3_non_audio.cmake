# Tests the AES3 non-audio mark of --aes3-non-audio (raw2bmx and bmxtranswrap) and a group whose pictures run at
# twice the sound edit rate (bmxtranswrap --group).
#
# The mark is checked byte for byte in the written file. Each marked track's AES3 audio descriptor carries
#   Channel Status Mode (3D10): one entry 3, FIXED (SMPTE ST 382 9.3.5 Table 4)
#   Fixed Channel Status Data (3D11): 24 bytes, byte 0 0x83 (professional, non-audio, emphasis '000', 48 kHz;
#   SMPTE ST 337 6.2), byte 2 0x08, 0x28 or 0x2c for 16, 20 or 24 bits (EBU Tech 3250), byte 23 the CRCC
#   (EBU Tech 3250 Appendix 1): 0x30, 0xdb, 0xb4.
# The test only checks; it writes no checksum file, so the "samples" and "data" modes do nothing more.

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

# The array of one 24-byte fixed channel status (batch header: count 1, size 24) for a word length.
function(status_pattern bits out_var)
    if(bits EQUAL 16)
        set(byte2 08)
        set(crc 30)
    elseif(bits EQUAL 20)
        set(byte2 28)
        set(crc db)
    else()
        set(byte2 2c)
        set(crc b4)
    endif()
    string(REPEAT "00" 20 zeros)
    set(${out_var} "00000001000000188300${byte2}${zeros}${crc}" PARENT_SCOPE)
endfunction()

function(expect_count file pattern expected what)
    file(READ "${file}" content HEX)
    string(REGEX MATCHALL "${pattern}" matches "${content}")
    list(LENGTH matches count)
    if(NOT count EQUAL expected)
        message(FATAL_ERROR "${file}: ${what}: ${count} found, ${expected} expected")
    endif()
endfunction()

# Runs a command that must fail with an error message matching `expected`.
function(expect_refused what expected)
    execute_process(COMMAND ${ARGN}
        OUTPUT_VARIABLE out
        ERROR_VARIABLE err
        RESULT_VARIABLE ret
    )
    if(ret EQUAL 0 OR NOT "${err}${out}" MATCHES "${expected}")
        message(FATAL_ERROR "${what} was not refused with '${expected}' (${ret}): ${ARGN}\n${err}${out}")
    endif()
endfunction()

# A number as lower case hexadecimal digits, zero padded to a width in digits.
function(hex_value value digits out_var)
    math(EXPR hex "${value}" OUTPUT_FORMAT HEXADECIMAL)
    string(SUBSTRING "${hex}" 2 -1 hex)
    string(TOLOWER "${hex}" hex)
    string(LENGTH "${hex}" length)
    math(EXPR pad "${digits} - ${length}")
    string(REPEAT "0" ${pad} zeros)
    set(${out_var} "${zeros}${hex}" PARENT_SCOPE)
endfunction()

# Two more readers. MediaInfo must parse the file with no error or warning line. ffprobe (FFmpeg) must read it with
# no error line; it is looked up in PATH, and each check is skipped when its tool is missing.
find_program(MEDIAINFO mediainfo)
find_program(FFPROBE ffprobe)
foreach(reader MEDIAINFO FFPROBE)
    if(NOT ${reader})
        message(STATUS "${reader} not found: its read check is skipped")
    endif()
endforeach()

function(expect_read_ok file)
    if(MEDIAINFO)
        execute_process(COMMAND ${MEDIAINFO} --Full ${file}
            OUTPUT_VARIABLE mi_out ERROR_VARIABLE mi_err RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR mi_err OR mi_out MATCHES "Error|Warning")
            message(FATAL_ERROR "${file}: MediaInfo reports an error (${ret}): ${mi_err}${mi_out}")
        endif()
    endif()
    if(FFPROBE)
        execute_process(COMMAND ${FFPROBE} -v error -show_entries stream=codec_type -of compact ${file}
            OUTPUT_QUIET ERROR_VARIABLE ff_err RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR NOT ff_err STREQUAL "")
            message(FATAL_ERROR "${file}: ffprobe reports an error (${ret}): ${ff_err}")
        endif()
    endif()
endfunction()

# MediaInfo 26.12 compares a file with an ARD ZDF profile (--MxfProfile). `accepted` is a regular expression of the
# findings that come from the test essence and not from the file bmx writes, or "" for none. Skipped without MediaInfo or
# with an earlier version, which ignores the option.
function(expect_mediainfo_profile file profile accepted)
    if(NOT MEDIAINFO)
        return()
    endif()
    execute_process(COMMAND ${MEDIAINFO} --Version OUTPUT_VARIABLE version)
    if(NOT version MATCHES "v([0-9]+[.][0-9]+)" OR CMAKE_MATCH_1 VERSION_LESS 26.12)
        message(STATUS "MediaInfo ${CMAKE_MATCH_1} has no ARD ZDF profile check: skipped")
        return()
    endif()
    execute_process(COMMAND ${MEDIAINFO} --MxfProfile=${profile} ${file}
        OUTPUT_VARIABLE mi_out ERROR_VARIABLE mi_err RESULT_VARIABLE ret)
    if(ret EQUAL 0 AND mi_out MATCHES "Compliant with *: ${profile}\n")
        return()
    endif()
    string(REGEX MATCHALL "MxfProfile *: [^\n]*" lines "${mi_out}")
    if(NOT ret EQUAL 0 OR lines STREQUAL "" OR mi_out MATCHES "More conformance errors")
        message(FATAL_ERROR "${file}: MediaInfo gives no ${profile} result (${ret}): ${mi_err}${mi_out}")
    endif()
    foreach(line ${lines})
        string(REGEX REPLACE "^MxfProfile *: " "" line "${line}")
        string(REPLACE " / " ";" findings "${line}")
        foreach(finding ${findings})
            if(accepted STREQUAL "" OR NOT finding MATCHES "${accepted}")
                message(FATAL_ERROR "${file}: MediaInfo ${profile}: ${finding}")
            endif()
        endforeach()
    endforeach()
endfunction()

# Channel Status Mode arrays of one entry: FIXED (03), as written for the mark.
set(fixed_mode "0000000100000001" "03")
string(CONCAT fixed_mode ${fixed_mode})
# The status that byte 0 0x87 (emphasis bit 2 set) would give; no longer written.
set(old_status "000000010000001887")
set(prefix "${AES3_TEST}")

run_command(${CREATE_TEST_ESSENCE} -t 42 -d 24 ${prefix}_audio)

if(AES3_TEST STREQUAL "raw2bmx_op1a")
    # One PCM track and one marked track at each word length.
    foreach(bits 16 20 24)
        run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_${bits}.mxf
            -q 24 --pcm ${prefix}_audio
            -q 24 --aes3-non-audio ${bits} --pcm ${prefix}_audio
        )
        status_pattern(${bits} status)
        expect_count(${prefix}_${bits}.mxf "${status}" 1 "${bits}-bit non-audio channel status")
        expect_count(${prefix}_${bits}.mxf "${fixed_mode}" 1 "FIXED channel status mode")
        expect_count(${prefix}_${bits}.mxf "${old_status}" 0 "channel status with byte 0 0x87")
        # The reader decodes the word length back from byte 2.
        execute_process(COMMAND ${MXF2RAW} -i ${prefix}_${bits}.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR NOT info MATCHES "aes3_non_audio *: ${bits}\n")
            message(FATAL_ERROR "mxf2raw does not read back ${bits} bits (${ret}): ${info}")
        endif()
    endforeach()

    # A 4-channel track (--track-map 0-3 on a 4-channel WAVE): the Fixed Channel Status Data array has one 24-byte
    # entry per channel (SMPTE ST 382 A.2 Table A.3: N is the Channel Count), each with the 20-bit non-audio status.
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_4.wav
        -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_4ch.mxf --track-map 0-3 --aes3-non-audio 20 --wave ${prefix}_4.wav)
    string(REPEAT "00" 20 zeros)
    string(REPEAT "830028${zeros}db" 4 entries)
    expect_count(${prefix}_4ch.mxf "0000000400000018${entries}" 1
        "Fixed Channel Status Data array of 4 entries, each the 20-bit non-audio status")
    execute_process(COMMAND ${MXF2RAW} -i ${prefix}_4ch.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "channel_count *: 4\n" OR NOT info MATCHES "aes3_non_audio *: 20\n")
        message(FATAL_ERROR "4-channel marked track (${ret}): ${info}")
    endif()

    # Unlocked audio (--locked false, SMPTE ST 382 Table 5): byte 0 0xa3 (bit 5 set), byte 2 0x28 for 20 bits and the
    # EBU Tech 3250 CRCC 0xad.
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_unlocked.mxf
        -q 24 --locked false --aes3-non-audio 20 --pcm ${prefix}_audio
    )
    string(REPEAT "00" 20 zeros)
    expect_count(${prefix}_unlocked.mxf "0000000100000018a30028${zeros}ad" 1 "unlocked 20-bit non-audio channel status")
    status_pattern(20 locked_status)
    expect_count(${prefix}_unlocked.mxf "${locked_status}" 0 "locked channel status in the unlocked file")

elseif(AES3_TEST STREQUAL "raw2bmx_rdd9")
    # RDD 9: two PCM tracks keep the RDD 9 status, two marked tracks get the non-audio one.
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t rdd9 -f 25 -o ${prefix}.mxf
        --mpeg2lg_422p_hl_1080i ${prefix}_video
        -q 24 --pcm ${prefix}_audio
        -q 24 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 20 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 20 --pcm ${prefix}_audio
    )
    status_pattern(20 status)
    expect_count(${prefix}.mxf "${status}" 2 "20-bit non-audio channel status")
    expect_count(${prefix}.mxf "${fixed_mode}" 2 "FIXED channel status mode")
    expect_count(${prefix}.mxf "000000010000001885" 2 "RDD 9 PCM channel status")
    expect_count(${prefix}.mxf "000000010000000101" 2 "MINIMUM channel status mode of the RDD 9 PCM tracks")
    # AES3 elements (SMPTE ST 382 element type 03h, frame-wrapped) for all four tracks, 24 frames each.
    expect_count(${prefix}.mxf "060e2b34010201010d01030116[0-9a-f][0-9a-f]03[0-9a-f][0-9a-f]" 96 "AES3 sound elements")
    expect_count(${prefix}.mxf "060e2b34010201010d01030116[0-9a-f][0-9a-f]0[124][0-9a-f][0-9a-f]" 0 "other sound elements")

    # --locked false in RDD 9: raw2bmx warns (RDD 9 requires locked audio) and still writes the unlocked non-audio
    # status (byte 0 0xa3, CRCC 0xad); the PCM track keeps the RDD 9 status 0x85.
    execute_process(COMMAND ${RAW2BMX} --regtest -t rdd9 -f 25 -o ${prefix}_unlocked.mxf
        --mpeg2lg_422p_hl_1080i ${prefix}_video
        -q 24 --locked false --aes3-non-audio 20 --pcm ${prefix}_audio
        -q 24 --locked false --pcm ${prefix}_audio
        OUTPUT_VARIABLE out ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0 OR NOT "${out}${err}" MATCHES "RDD9 requires audio locked true")
        message(FATAL_ERROR "RDD 9 --locked false (${ret}): ${out}${err}")
    endif()
    string(REPEAT "00" 20 zeros)
    expect_count(${prefix}_unlocked.mxf "0000000100000018a30028${zeros}ad" 1 "RDD 9 unlocked 20-bit non-audio channel status")
    expect_count(${prefix}_unlocked.mxf "000000010000001885" 1 "RDD 9 PCM channel status of the unlocked PCM track")

elseif(AES3_TEST STREQUAL "raw2bmx_rdd9_ard_zdf_hdf")
    # ARD_ZDF_HDF01a v1.1: every audio track has Channel Status Mode 2 STANDARD with one entry; PCM 85 00 04 and CRCC
    # 0x60, Dolby E 83 00 04 and CRCC 0x39 whatever the word length; the Dolby E label is written in this RDD 9
    # profile.
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_video)
    set(label "060e2b34040101010402020203021c00")
    foreach(bits 16 20)
        run_command(${RAW2BMX} --regtest -t rdd9 --ard-zdf-hdf -f 25 -o ${prefix}_${bits}.mxf
            --mpeg2lg_422p_hl_1080i ${prefix}_video
            -q 24 --pcm ${prefix}_audio
            -q 24 --pcm ${prefix}_audio
            -q 24 --aes3-non-audio ${bits} --sound-coding urn:smpte:ul:060e2b34.04010101.04020202.03021c00
                --pcm ${prefix}_audio
            -q 24 --aes3-non-audio ${bits} --sound-coding urn:smpte:ul:060e2b34.04010101.04020202.03021c00
                --pcm ${prefix}_audio
        )
        string(REPEAT "00" 20 zeros)
        expect_count(${prefix}_${bits}.mxf "0000000100000018830004${zeros}39" 2 "ARD ZDF Dolby E channel status")
        expect_count(${prefix}_${bits}.mxf "0000000100000018850004${zeros}60" 2 "ARD ZDF PCM channel status")
        expect_count(${prefix}_${bits}.mxf "000000010000000102" 4 "STANDARD channel status mode")
        expect_count(${prefix}_${bits}.mxf "${fixed_mode}" 0 "FIXED channel status mode")
        expect_count(${prefix}_${bits}.mxf "0010${label}" 2 "Dolby E Sound Essence Coding")
    endforeach()

elseif(AES3_TEST STREQUAL "bmxtranswrap")
    # A marked track keeps its mark and word length; --aes3-non-audio marks every track.
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_input.mxf
        -q 24 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 16 --pcm ${prefix}_audio
    )
    run_command(${BMXTRANSWRAP} --regtest -t op1a -o ${prefix}_kept.mxf ${prefix}_input.mxf)
    status_pattern(16 status16)
    expect_count(${prefix}_kept.mxf "${status16}" 1 "16-bit non-audio channel status kept")

    run_command(${BMXTRANSWRAP} --regtest -t op1a --aes3-non-audio 24 -o ${prefix}_all.mxf ${prefix}_input.mxf)
    status_pattern(24 status24)
    expect_count(${prefix}_all.mxf "${status24}" 2 "24-bit non-audio channel status on every track")

    # A clip type that cannot carry the mark (WAVE) writes the track as PCM and says so.
    # The warning goes to the log on standard output.
    execute_process(COMMAND ${BMXTRANSWRAP} --regtest -t wave -o ${prefix}.wav ${prefix}_input.mxf
        OUTPUT_VARIABLE out ERROR_VARIABLE err RESULT_VARIABLE ret)
    set(err "${out}${err}")
    if(NOT ret EQUAL 0 OR NOT err MATCHES "Input track is marked as AES3 non-audio data; the output clip type cannot carry")
        message(FATAL_ERROR "rewrapping a marked track to WAVE did not warn that the mark is dropped (${ret}): ${err}")
    endif()

    # A group whose rates are not an integer multiple of each other (25 fps pictures, 30 Hz sound) is refused
    # with exit status 1. A crash gives another status.
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_video25.mxf --avci100_1080i ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a -f 30 -o ${prefix}_sound30.mxf -q 24 --pcm ${prefix}_audio)
    execute_process(COMMAND ${BMXTRANSWRAP} --regtest -t op1a --group -o ${prefix}_group.mxf
            ${prefix}_video25.mxf ${prefix}_sound30.mxf
        OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 1 OR NOT err MATCHES "Incompatible group edit rate \\(25/1\\) and member edit rate \\(30/1\\)")
        message(FATAL_ERROR "a 25 fps and 30 Hz group was not refused (${ret}): ${err}")
    endif()
    execute_process(COMMAND ${MXF2RAW} --regtest --group ${prefix}_video25.mxf ${prefix}_sound30.mxf
        OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 1 OR NOT err MATCHES "Incompatible group edit rate \\(25/1\\) and member edit rate \\(30/1\\)")
        message(FATAL_ERROR "a 25 fps and 30 Hz group was not refused by mxf2raw (${ret}): ${err}")
    endif()

    # An AS-11 file does not take an input's mark: a warning says so, and the option still sets it.
    execute_process(COMMAND ${BMXTRANSWRAP} --regtest -t as11op1a -o ${prefix}_as11.mxf ${prefix}_input.mxf
        OUTPUT_VARIABLE out ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0 OR NOT "${out}${err}" MATCHES "the mark is not carried into an AS-11 file")
        message(FATAL_ERROR "the AS-11 output did not warn about the dropped mark (${ret}): ${out}${err}")
    endif()
    expect_count(${prefix}_as11.mxf "${status16}" 0 "16-bit non-audio channel status in AS-11")
    run_command(${BMXTRANSWRAP} --regtest -t as11op1a --aes3-non-audio 16 -o ${prefix}_as11_opt.mxf
        ${prefix}_input.mxf)
    expect_count(${prefix}_as11_opt.mxf "${status16}" 2 "16-bit non-audio channel status set in AS-11")

    # An output track merging a PCM and a marked input is refused unless the option sets the mark.
    execute_process(COMMAND ${BMXTRANSWRAP} --regtest -t op1a --track-map "0,1" -o ${prefix}_merged.mxf
            ${prefix}_input.mxf
        OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(ret EQUAL 0 OR NOT err MATCHES "merges input tracks with different AES3 non-audio marks")
        message(FATAL_ERROR "merging a PCM and a marked input was not refused (${ret}): ${err}")
    endif()
    run_command(${BMXTRANSWRAP} --regtest -t op1a --track-map "0,1" --aes3-non-audio 16 -o ${prefix}_merged_opt.mxf
        ${prefix}_input.mxf)
    # The merged track has two channels: an array of two channel status entries
    string(REPEAT "00" 20 zeros)
    expect_count(${prefix}_merged_opt.mxf "0000000200000018830008${zeros}30830008${zeros}30" 1
        "16-bit non-audio channel status on both channels of the merged track")

elseif(AES3_TEST STREQUAL "group_split")
    # 50p pictures with 25 Hz sound: the group runs at 50 Hz and keeps the picture track and both sound tracks.
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a -f 50 -o ${prefix}_video.mxf --avci100_1080p ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_sound.mxf
        -q 24 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 20 --pcm ${prefix}_audio
    )
    run_command(${BMXTRANSWRAP} --regtest -t op1a --group -o ${prefix}.mxf ${prefix}_video.mxf ${prefix}_sound.mxf)

    execute_process(COMMAND ${MXF2RAW} -i ${prefix}.mxf
        OUTPUT_VARIABLE info
        ERROR_VARIABLE info_err
        RESULT_VARIABLE ret
    )
    if(NOT ret EQUAL 0)
        message(FATAL_ERROR "mxf2raw failed (${ret}): ${info_err}")
    endif()
    if(NOT info MATCHES "edit_rate *: 50/1")
        message(FATAL_ERROR "group output does not run at 50/1:\n${info}")
    endif()
    if(NOT info MATCHES "duration *: [^\n]*count='24'")
        message(FATAL_ERROR "group output does not hold the 24 picture frames:\n${info}")
    endif()
    string(REGEX MATCHALL "essence_type *: AVCI_100_1080p" pictures "${info}")
    string(REGEX MATCHALL "essence_type *: WAVE_PCM" sounds "${info}")
    list(LENGTH pictures num_pictures)
    list(LENGTH sounds num_sounds)
    if(NOT num_pictures EQUAL 1 OR NOT num_sounds EQUAL 2)
        message(FATAL_ERROR "group output has ${num_pictures} picture and ${num_sounds} sound tracks, 1 and 2 expected")
    endif()
    status_pattern(20 status)
    expect_count(${prefix}.mxf "${status}" 1 "20-bit non-audio channel status in the group output")

    # The sound extracted from the group output equals the sound file's, sample for sample, over the 24 pictures
    # (12 sound frames of 1920 samples).
    run_command(${MXF2RAW} --ess-out ${prefix}_out ${prefix}.mxf)
    run_command(${MXF2RAW} --ess-out ${prefix}_in ${prefix}_sound.mxf)
    foreach(track 0 1)
        file(READ ${prefix}_out_a${track}.raw out_bytes HEX)
        file(READ ${prefix}_in_a${track}.raw in_bytes HEX)
        string(LENGTH "${out_bytes}" out_length)
        string(SUBSTRING "${in_bytes}" 0 ${out_length} in_prefix)
        if(out_length EQUAL 0 OR NOT out_bytes STREQUAL in_prefix)
            message(FATAL_ERROR "sound track ${track} of the group output differs from its input")
        endif()
    endforeach()

    # The same group with the sound file listed first: the group position must not come from the split sound member,
    # or every other picture is skipped. The pictures equal the input's.
    run_command(${BMXTRANSWRAP} --regtest -t op1a --group -o ${prefix}_sound_first.mxf
        ${prefix}_sound.mxf ${prefix}_video.mxf)
    run_command(${MXF2RAW} --ess-out ${prefix}_sound_first ${prefix}_sound_first.mxf)
    run_command(${MXF2RAW} --ess-out ${prefix}_video_in ${prefix}_video.mxf)
    file(READ ${prefix}_sound_first_v0.raw first_pictures HEX)
    file(READ ${prefix}_video_in_v0.raw in_pictures HEX)
    if(NOT first_pictures STREQUAL in_pictures)
        message(FATAL_ERROR "the pictures of the group with the sound listed first differ from the input's")
    endif()
    foreach(track 0 1)
        file(READ ${prefix}_sound_first_a${track}.raw first_bytes HEX)
        file(READ ${prefix}_out_a${track}.raw out_bytes HEX)
        if(NOT first_bytes STREQUAL out_bytes)
            message(FATAL_ERROR "sound track ${track} of the group with the sound listed first differs")
        endif()
    endforeach()

    # An odd start (--start 1) begins in the middle of the first sound frame: the 23 group frames carry the sound
    # from sample 960 on, 960 samples of 3 bytes per frame.
    run_command(${BMXTRANSWRAP} --regtest -t op1a --group --start 1 -o ${prefix}_odd.mxf
        ${prefix}_video.mxf ${prefix}_sound.mxf)
    run_command(${MXF2RAW} --ess-out ${prefix}_odd ${prefix}_odd.mxf)
    math(EXPR odd_offset "960 * 3 * 2")
    math(EXPR odd_length "23 * 960 * 3 * 2")
    foreach(track 0 1)
        file(READ ${prefix}_odd_a${track}.raw odd_bytes HEX)
        file(READ ${prefix}_in_a${track}.raw in_bytes HEX)
        string(LENGTH "${odd_bytes}" length)
        string(SUBSTRING "${in_bytes}" ${odd_offset} ${odd_length} in_part)
        if(NOT length EQUAL odd_length OR NOT odd_bytes STREQUAL in_part)
            message(FATAL_ERROR "sound track ${track} of the group started at 1 does not start at sample 960 "
                                "or does not hold 23 frames (${length} hex digits, ${odd_length} expected)")
        endif()
    endforeach()

    # Other picture rates: 59.94p pictures with 29.97 Hz sound split into the 48 kHz sequence 801, 801, 800, 801, 801
    # (19219 samples over 24 pictures), and 60p pictures with 15 Hz and 20 Hz sound (factors 4 and 3, 800 samples per
    # picture). The picture is VC-3 1253, which raw2bmx writes at these rates.
    run_command(${CREATE_TEST_ESSENCE} -t 40 -d 24 ${prefix}_vc3)
    foreach(case "60000/1001;30000/1001;19219" "60;15;19200" "60;20;19200")
        list(GET case 0 picture_rate)
        list(GET case 1 sound_rate)
        list(GET case 2 samples)
        string(REPLACE "/" "_" name "${picture_rate}_${sound_rate}")
        set(edit_rate ${picture_rate})
        if(NOT edit_rate MATCHES "/")
            set(edit_rate "${edit_rate}/1")
        endif()
        run_command(${RAW2BMX} --regtest -t op1a -f ${picture_rate} -o ${prefix}_${name}_video.mxf
            --vc3_1080p_1253 ${prefix}_vc3)
        run_command(${RAW2BMX} --regtest -t op1a -f ${sound_rate} -o ${prefix}_${name}_sound.mxf -q 24 --pcm ${prefix}_audio)
        run_command(${BMXTRANSWRAP} --regtest -t op1a --group -o ${prefix}_${name}.mxf
            ${prefix}_${name}_video.mxf ${prefix}_${name}_sound.mxf)
        execute_process(COMMAND ${MXF2RAW} -i ${prefix}_${name}.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR NOT info MATCHES "edit_rate *: ${edit_rate}\n" OR NOT info MATCHES "duration *: [^\n]*count='24'")
            message(FATAL_ERROR "${picture_rate} group with ${sound_rate} sound (${ret}):\n${info}")
        endif()
        run_command(${MXF2RAW} --ess-out ${prefix}_${name}_out ${prefix}_${name}.mxf)
        run_command(${MXF2RAW} --ess-out ${prefix}_${name}_in ${prefix}_${name}_sound.mxf)
        file(READ ${prefix}_${name}_out_a0.raw out_bytes HEX)
        file(READ ${prefix}_${name}_in_a0.raw in_bytes HEX)
        string(LENGTH "${out_bytes}" out_length)
        math(EXPR expected_length "${samples} * 3 * 2")
        string(SUBSTRING "${in_bytes}" 0 ${out_length} in_prefix)
        if(NOT out_length EQUAL expected_length OR NOT out_bytes STREQUAL in_prefix)
            math(EXPR out_samples "${out_length} / 6")
            message(FATAL_ERROR "${picture_rate} group with ${sound_rate} sound: ${out_samples} samples, ${samples} expected, or different samples")
        endif()
    endforeach()

    # Each part carries its own group position: at 59.94 an odd start drops the first 801 samples, and the 23 pictures
    # carry the next 18418 (19219 - 801) samples of the input in the 801, 800, 801, 801, 801 order of the sequence.
    set(name ${prefix}_60000_1001_30000_1001)
    run_command(${BMXTRANSWRAP} --regtest -t op1a --group --start 1 -o ${name}_odd.mxf
        ${name}_video.mxf ${name}_sound.mxf)
    run_command(${MXF2RAW} --ess-out ${name}_odd ${name}_odd.mxf)
    file(READ ${name}_odd_a0.raw odd_bytes HEX)
    file(READ ${name}_in_a0.raw in_bytes HEX)
    string(LENGTH "${odd_bytes}" length)
    math(EXPR odd_offset "801 * 3 * 2")
    math(EXPR odd_length "18418 * 3 * 2")
    string(SUBSTRING "${in_bytes}" ${odd_offset} ${odd_length} in_part)
    if(NOT length EQUAL odd_length OR NOT odd_bytes STREQUAL in_part)
        message(FATAL_ERROR "the 59.94 group started at 1 does not hold samples 801 to 19218 of the input "
                            "(${length} hex digits, ${odd_length} expected)")
    endif()

    # A sound member whose sequence offset is not 0 is not split: the group stays at the sound rate, 29.97, and the
    # 59.94 picture track is left out with a warning.
    run_command(${RAW2BMX} --regtest -t op1a -f 30000/1001 --seq-off 1 -o ${name}_offset_sound.mxf
        -q 24 --pcm ${prefix}_audio)
    execute_process(COMMAND ${BMXTRANSWRAP} --regtest -t op1a --group -o ${name}_offset.mxf
            ${name}_video.mxf ${name}_offset_sound.mxf
        OUTPUT_VARIABLE out ERROR_VARIABLE err RESULT_VARIABLE ret)
    execute_process(COMMAND ${MXF2RAW} -i ${name}_offset.mxf OUTPUT_VARIABLE info RESULT_VARIABLE info_ret)
    if(NOT ret EQUAL 0 OR NOT "${out}${err}" MATCHES "Ignoring track 0 \\(essence type 'VC3 1080p 1253'\\)"
       OR NOT info_ret EQUAL 0 OR NOT info MATCHES "edit_rate *: 30000/1001\n" OR info MATCHES "VC3")
        message(FATAL_ERROR "a sound member with sequence offset 1 was split or the pictures were kept (${ret}):\n"
                            "${out}${err}\n${info}")
    endif()

elseif(AES3_TEST STREQUAL "sound_coding")
    # --sound-coding writes Sound Essence Coding (local tag 3D06, 16 bytes) in OP-1A only: RDD 9 has no such property
    # (RDD 9 section 7), and bmxtranswrap does not copy it.
    set(label "060e2b34040101010402020203021c00")
    set(coding "3d060010${label}")
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_op1a.mxf
        -q 24 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 20 --sound-coding urn:smpte:ul:060e2b34.04010101.04020202.03021c00 --pcm ${prefix}_audio
    )
    expect_count(${prefix}_op1a.mxf "${coding}" 1 "Sound Essence Coding in OP-1A")

    # AS-02, Avid, D10 and WAVE refuse --sound-coding.
    foreach(clip_type as02 avid d10 wave)
        expect_refused("--sound-coding in ${clip_type}" "Sound essence coding is only supported for OP-1A clips"
            ${RAW2BMX} --regtest -t ${clip_type} -f 25 -o ${prefix}_${clip_type}
            -q 24 --sound-coding urn:smpte:ul:060e2b34.04010101.04020202.03021c00 --pcm ${prefix}_audio)
    endforeach()

    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t rdd9 -f 25 -o ${prefix}_rdd9.mxf
        --mpeg2lg_422p_hl_1080i ${prefix}_video
        -q 24 --pcm ${prefix}_audio
        -q 24 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 20 --sound-coding urn:smpte:ul:060e2b34.04010101.04020202.03021c00 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 20 --sound-coding urn:smpte:ul:060e2b34.04010101.04020202.03021c00 --pcm ${prefix}_audio
    )
    expect_count(${prefix}_rdd9.mxf "${label}" 0 "Sound Essence Coding in RDD 9")

    run_command(${BMXTRANSWRAP} --regtest -t op1a -o ${prefix}_rewrapped.mxf ${prefix}_op1a.mxf)
    expect_count(${prefix}_rewrapped.mxf "${label}" 0 "Sound Essence Coding after bmxtranswrap")
    status_pattern(20 status)
    expect_count(${prefix}_rewrapped.mxf "${status}" 1 "20-bit non-audio channel status after bmxtranswrap")

    # The labelled track still reads as PCM sound.
    execute_process(COMMAND ${MXF2RAW} -i ${prefix}_op1a.mxf
        OUTPUT_VARIABLE info
        ERROR_VARIABLE info_err
        RESULT_VARIABLE ret
    )
    if(NOT ret EQUAL 0 OR NOT info_err STREQUAL "")
        message(FATAL_ERROR "mxf2raw failed or warned (${ret}): ${info_err}")
    endif()
    string(REGEX MATCHALL "essence_type *: WAVE_PCM" sounds "${info}")
    list(LENGTH sounds num_sounds)
    if(NOT num_sounds EQUAL 2)
        message(FATAL_ERROR "the labelled file has ${num_sounds} PCM sound tracks, 2 expected")
    endif()
    # mxf2raw -i lists the mark and the label of the marked track only; the plain PCM track shows neither.
    string(REGEX MATCHALL "aes3_non_audio *: 20" marks "${info}")
    string(REGEX MATCHALL "sound_coding *: urn:smpte:ul:060e2b34\\.04010101\\.04020202\\.03021c00" codings "${info}")
    string(REGEX MATCHALL "aes3_non_audio *: " any_marks "${info}")
    string(REGEX MATCHALL "sound_coding *: " any_codings "${info}")
    list(LENGTH marks num_marks)
    list(LENGTH codings num_codings)
    list(LENGTH any_marks num_any_marks)
    list(LENGTH any_codings num_any_codings)
    if(NOT num_marks EQUAL 1 OR NOT num_any_marks EQUAL 1)
        message(FATAL_ERROR "mxf2raw lists ${num_any_marks} aes3_non_audio items (${num_marks} of 20 bits), 1 expected:\n${info}")
    endif()
    if(NOT num_codings EQUAL 1 OR NOT num_any_codings EQUAL 1)
        message(FATAL_ERROR "mxf2raw lists ${num_any_codings} sound_coding items (${num_codings} Dolby E), 1 expected:\n${info}")
    endif()

elseif(AES3_TEST STREQUAL "raw2bmx_op1a_rdd32")
    # The SMPTE RDD 32 (XAVC MXF) structure the delivery script's uhd profile asks for: KAG 512 (7.1), one CP system
    # item per content package and AES3 sound elements only, each AES3 descriptor with Channel Status Mode and Fixed
    # Channel Status Data (Annex B): MINIMUM 0x85 for PCM, FIXED 0x83 for the marked track.
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a --aes-3 --kag-size-512 --system-item -f 25 -o ${prefix}.mxf
        --avci100_1080p ${prefix}_video
        -q 24 --pcm ${prefix}_audio
        -q 24 --aes3-non-audio 20 --pcm ${prefix}_audio
    )
    expect_count(${prefix}.mxf "0d0102010102040083[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]0001000300000200" 1
        "closed complete header partition with KAG 512")
    expect_count(${prefix}.mxf "060e2b34020501010d01030104010100" 24 "CP system items")
    expect_count(${prefix}.mxf "060e2b34010201010d01030116[0-9a-f][0-9a-f]03[0-9a-f][0-9a-f]" 48 "AES3 sound elements")
    expect_count(${prefix}.mxf "060e2b34010201010d01030116[0-9a-f][0-9a-f]01[0-9a-f][0-9a-f]" 0 "BWF sound elements")
    expect_count(${prefix}.mxf "000000010000000101" 1 "MINIMUM channel status mode of the PCM track")
    expect_count(${prefix}.mxf "000000010000001885" 1 "PCM channel status byte 0 0x85")
    status_pattern(20 status)
    expect_count(${prefix}.mxf "${status}" 1 "20-bit non-audio channel status")
    expect_count(${prefix}.mxf "${fixed_mode}" 1 "FIXED channel status mode")
    # System Metadata Pack (SMPTE ST 385 via RDD 32 5.3.3): BER length 57, bitmap 0x5C, content package rate 0x04
    # (25, index 2), type 00, channel handle 0000, then the continuity count 0000 to 0017 over the 24 packages.
    set(system_pack "060e2b34020501010d01030104010100830000395c04000000")
    expect_count(${prefix}.mxf "${system_pack}[0-9a-f][0-9a-f][0-9a-f][0-9a-f]060e2b34" 24 "system metadata packs")
    expect_count(${prefix}.mxf "${system_pack}0000060e2b34" 1 "continuity count 0")
    expect_count(${prefix}.mxf "${system_pack}0017060e2b34" 1 "continuity count 23")
    # With a data item (ST 436 ANC data) the bitmap is 0x5E.
    run_command(${CREATE_TEST_ESSENCE} -t 43 -d 24 ${prefix}_anc)
    run_command(${RAW2BMX} --regtest -t op1a --aes-3 --kag-size-512 --system-item -f 25 -o ${prefix}_anc.mxf
        --avci100_1080p ${prefix}_video
        --anc-const 24 --anc ${prefix}_anc
        -q 24 --pcm ${prefix}_audio
    )
    expect_count(${prefix}_anc.mxf "060e2b34020501010d01030104010100830000395e04" 24 "system metadata bitmap 0x5E with a data item")
    # Package Metadata Set with one block (key byte 16 = 01, length 0x43): CP tag 0x83, length 64, an extended UMID
    # (length byte 0x33) with a zero Source Pack (RDD 32 5.3.4); its basic part is the material package UMID.
    # (--regtest makes deterministic UMIDs, so the label is not checked.)
    set(body_umid_set "060e2b34024301010d0103010401020183000043830040")
    expect_count(${prefix}.mxf "${body_umid_set}" 24 "Package Metadata Sets with a Body UMID")
    file(READ ${prefix}.mxf content HEX)
    string(FIND "${content}" "${body_umid_set}" set_at)
    string(LENGTH "${body_umid_set}" set_prefix_len)
    # The UMID follows: 12-byte label, length byte, 19 bytes, 32-byte Source Pack.
    math(EXPR umid_at "${set_at} + ${set_prefix_len}")
    string(SUBSTRING "${content}" ${umid_at} 128 body_umid)
    string(SUBSTRING "${body_umid}" 0 24 umid_label)
    string(SUBSTRING "${body_umid}" 24 2 umid_length)
    string(SUBSTRING "${body_umid}" 26 38 umid_number)
    string(SUBSTRING "${body_umid}" 64 64 source_pack)
    string(REPEAT "00" 32 zero_source_pack)
    # The same label and numbers in the header metadata, before the first system item (the length byte is not
    # compared: --regtest leaves it 00 in the package UMIDs).
    string(SUBSTRING "${content}" 0 ${set_at} header)
    string(REGEX MATCH "${umid_label}[0-9a-f][0-9a-f]${umid_number}" basic_umid "${header}")
    if(NOT umid_length STREQUAL "33" OR
            NOT source_pack STREQUAL zero_source_pack OR NOT basic_umid)
        message(FATAL_ERROR "Body UMID ${body_umid}: not the material package UMID as an extended UMID")
    endif()
    # --regtest numbers the material package 00..01 and the file source package 00..02: the Body UMID must be the
    # material one, as mxf2raw prints the package UIDs (the material package is listed first).
    string(REPEAT "00" 18 zeros18)
    if(NOT umid_number STREQUAL "${zeros18}01")
        message(FATAL_ERROR "Body UMID number ${umid_number} is not the regtest material package number 00..01")
    endif()
    execute_process(COMMAND ${MXF2RAW} -i ${prefix}.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    string(FIND "${info}" "MaterialPackage #0:" material_at)
    set(material_block "")
    if(NOT material_at EQUAL -1)
        string(SUBSTRING "${info}" ${material_at} 200 material_block)
    endif()
    if(NOT ret EQUAL 0 OR material_at EQUAL -1 OR NOT material_block MATCHES
            "package_uid +: urn:smpte:umid:00000000\\.00000000\\.00000000\\.00000000\\.00000000\\.00000000\\.00000000\\.00000001")
        message(FATAL_ERROR "the material package of ${prefix}.mxf is not 00..01 (${ret}): ${material_block}")
    endif()

elseif(AES3_TEST STREQUAL "raw2bmx_op1a_xavc_cbg")
    # XAVC Intra CBG (SMPTE RDD 32 7.3.1.1, 7.4.2): the slice data of each AVC frame padded with a filler data
    # NAL unit to the coded frame size, the index table and the essence in the header partition, one CBE index segment with Index Start Position and Index Duration 0,
    # Slice Count 0 and an empty Index Entry Array. The slices of the AVC-Intra test frames are 559104
    # bytes; the CBG size is 600000. RDD 32 C.1.1 counts only slice data and padding, so the 9728 bytes of the first
    # frame's headers come on top (the headers of the other frames, 9216 bytes, are padded to the same size).
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 6 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a --aes-3 --kag-size-512 --system-item --xavc-intra-cbg 600000 -f 25
        -o ${prefix}.mxf --avc_high_422_intra ${prefix}_video -q 24 --pcm ${prefix}_audio
    )
    # Header partition: Index Byte Count 512, IndexSID 1, BodySID 2; no body partition
    # (Index Byte Count, IndexSID, BodyOffset, BodySID)
    expect_count(${prefix}.mxf
        "060e2b34020501010d01020101020400[0-9a-f]+000000000000020000000001000000000000000000000002"
        1 "closed complete header partition holding the index table and the essence")
    expect_count(${prefix}.mxf "060e2b34020501010d01020101030[0-9a-f]00" 0 "body partitions")
    # Picture elements of 9728 + 600000 bytes (BER 83 094dc0)
    expect_count(${prefix}.mxf "060e2b34010201010d0103011501050083094dc0" 6 "609728-byte picture elements")
    # Padding: one filler data NAL unit per frame (start code, NAL header 0x0c, 0xff bytes, 0x80)
    expect_count(${prefix}.mxf "000000010cffffffff" 6 "filler data NAL units")
    string(REPEAT "00" 8 zero64)
    expect_count(${prefix}.mxf "3f0c0008${zero64}3f0d0008${zero64}3f050004" 1
        "Index Start Position and Index Duration 0")
    expect_count(${prefix}.mxf "3f080001003f0e000100" 1 "Slice Count 0 and PosTableCount 0")
    expect_count(${prefix}.mxf "3f0a0008${zero64}" 1 "empty Index Entry Array")
    # The test frames carry no HRD parameters: AVC Maximum Bitrate is the CBG size x the rounded frame rate x 8
    # (RDD 32 Table D.4 note), 120000000 at 25, 144000000 at 29.97 (30) and 240000000 at 50. Its local tag is dynamic:
    # it is read from the primer pack. Without CBG the property is not written.
    set(max_bitrate_ul "060e2b340101010e04010606010b0000")
    foreach(case "25;07270e00" "30000/1001;08954400" "50;0e4e1c00")
        list(GET case 0 rate)
        list(GET case 1 bitrate_hex)
        string(REPLACE "/" "_" name "${prefix}_rate_${rate}")
        run_command(${RAW2BMX} --regtest -t op1a --xavc-intra-cbg 600000 -f ${rate} -o ${name}.mxf
            --avc_high_422_intra ${prefix}_video)
        file(READ ${name}.mxf hex HEX)
        if(NOT hex MATCHES "([0-9a-f][0-9a-f][0-9a-f][0-9a-f])${max_bitrate_ul}")
            message(FATAL_ERROR "${name}.mxf: no AVC Maximum Bitrate in the primer pack")
        endif()
        expect_count(${name}.mxf "${CMAKE_MATCH_1}0004${bitrate_hex}" 1 "AVC Maximum Bitrate at ${rate}")
    endforeach()
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_no_cbg.mxf --avc_high_422_intra ${prefix}_video)
    expect_count(${prefix}_no_cbg.mxf "${max_bitrate_ul}" 0 "AVC Maximum Bitrate without CBG")
    # A frame larger than the CBG size is refused
    execute_process(COMMAND ${RAW2BMX} --regtest -t op1a --xavc-intra-cbg 500000 -f 25 -o ${prefix}_small.mxf
            --avc_high_422_intra ${prefix}_video
        OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(ret EQUAL 0 OR NOT err MATCHES "exceeds the CBG coded frame size")
        message(FATAL_ERROR "a frame larger than the CBG size was not refused (${ret}): ${err}")
    endif()
    # --body-part would be overridden by the CBG minimal partitions: refused
    execute_process(COMMAND ${RAW2BMX} --regtest -t op1a --body-part --xavc-intra-cbg 600000 -f 25
            -o ${prefix}_body.mxf --avc_high_422_intra ${prefix}_video
        OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(ret EQUAL 0 OR NOT err MATCHES "cannot be combined with --body-part")
        message(FATAL_ERROR "--xavc-intra-cbg with --body-part was not refused (${ret}): ${err}")
    endif()

elseif(AES3_TEST STREQUAL "refusals")
    # The fork's raw2bmx and bmxtranswrap options refuse invalid values and clip types that cannot carry them.
    set(invalid "Invalid value")
    set(dolby_e urn:smpte:ul:060e2b34.04010101.04020202.03021c00)
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 6 ${prefix}_avci)
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 6 ${prefix}_mpeg2)
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_input.mxf
        -q 24 --aes3-non-audio 20 --pcm ${prefix}_audio)

    # --aes3-non-audio takes 16, 20 or 24, in OP-1A and RDD 9 clips only.
    foreach(value 18 0 abc)
        expect_refused("raw2bmx --aes3-non-audio ${value}" "${invalid} '${value}' for Option '--aes3-non-audio'"
            ${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_bad.mxf -q 24 --aes3-non-audio ${value} --pcm ${prefix}_audio)
        expect_refused("bmxtranswrap --aes3-non-audio ${value}" "${invalid} '${value}' for Option '--aes3-non-audio'"
            ${BMXTRANSWRAP} --regtest -t op1a --aes3-non-audio ${value} -o ${prefix}_bad.mxf ${prefix}_input.mxf)
    endforeach()
    set(no_aes3 "AES3 non-audio is only supported for OP-1A and RDD 9 clips")
    expect_refused("raw2bmx -t as02 --aes3-non-audio" "${no_aes3}"
        ${RAW2BMX} --regtest -t as02 -f 25 -o ${prefix}_as02 -q 24 --aes3-non-audio 20 --pcm ${prefix}_audio)
    expect_refused("raw2bmx -t avid --aes3-non-audio" "${no_aes3}"
        ${RAW2BMX} --regtest -t avid -f 25 -o ${prefix}_avid -q 24 --aes3-non-audio 20 --pcm ${prefix}_audio)
    expect_refused("bmxtranswrap -t as02 --aes3-non-audio" "${no_aes3}"
        ${BMXTRANSWRAP} --regtest -t as02 --aes3-non-audio 20 -o ${prefix}_as02t ${prefix}_input.mxf)
    # Only sound carries AES3 channel status: the mark on a picture input is refused, and no file is written.
    file(REMOVE ${prefix}_picture.mxf)
    expect_refused("raw2bmx --aes3-non-audio on a picture input"
        "--aes3-non-audio applies only to sound inputs, not to '${prefix}_avci'"
        ${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_picture.mxf
            --aes3-non-audio 20 --avci100_1080i ${prefix}_avci -q 24 --pcm ${prefix}_audio)
    if(EXISTS ${prefix}_picture.mxf)
        message(FATAL_ERROR "a refused --aes3-non-audio left ${prefix}_picture.mxf")
    endif()

    # A clip-wrapped element gets its length after the essence, which needs a seek back that a single pass write
    # cannot make: OP-Atom (always clip-wrapped) and --clip-wrap are refused with --single-pass and --file-md5.
    foreach(case "--opatom;--single-pass" "--opatom;--file-md5" "--clip-wrap;--single-pass")
        list(GET case 0 wrap)
        list(GET case 1 pass)
        file(REMOVE ${prefix}_single.mxf)
        expect_refused("raw2bmx ${wrap} ${pass}" "${wrap} cannot be written in a single pass"
            ${RAW2BMX} --regtest -t op1a ${wrap} ${pass} -f 25 -o ${prefix}_single.mxf -q 24 --pcm ${prefix}_audio)
        if(EXISTS ${prefix}_single.mxf)
            message(FATAL_ERROR "a refused ${wrap} ${pass} left ${prefix}_single.mxf")
        endif()
    endforeach()

    # --sound-coding takes a UL, in OP-1A clips only.
    foreach(value not-a-label urn:smpte:ul:060e2b34)
        expect_refused("raw2bmx --sound-coding ${value}" "${invalid} '${value}' for Option '--sound-coding'"
            ${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_bad.mxf -q 24 --sound-coding ${value} --pcm ${prefix}_audio)
    endforeach()
    expect_refused("raw2bmx -t as02 --sound-coding" "Sound essence coding is only supported for OP-1A clips"
        ${RAW2BMX} --regtest -t as02 -f 25 -o ${prefix}_as02s -q 24 --sound-coding ${dolby_e} --pcm ${prefix}_audio)

    # --xavc-intra-cbg takes a positive size, for an OP-1A clip with AVC High 10 or 4:2:2 Intra video.
    foreach(value 0 -5 abc)
        expect_refused("raw2bmx --xavc-intra-cbg ${value}" "${invalid} '${value}' for Option '--xavc-intra-cbg'"
            ${RAW2BMX} --regtest -t op1a --xavc-intra-cbg ${value} -f 25 -o ${prefix}_bad.mxf
                --avc_high_422_intra ${prefix}_avci)
    endforeach()
    set(cbg_needs "--xavc-intra-cbg requires an OP-1A clip and AVC High 10 or 4:2:2 Intra video")
    file(REMOVE ${prefix}_mpeg2.mxf ${prefix}_novideo.mxf ${prefix}_avci100.mxf)
    expect_refused("raw2bmx --xavc-intra-cbg with MPEG-2 video" "${cbg_needs}"
        ${RAW2BMX} --regtest -t op1a --xavc-intra-cbg 600000 -f 25 -o ${prefix}_mpeg2.mxf
            --mpeg2lg_422p_hl_1080i ${prefix}_mpeg2)
    expect_refused("raw2bmx -t as02 --xavc-intra-cbg" "${cbg_needs}"
        ${RAW2BMX} --regtest -t as02 --xavc-intra-cbg 600000 -f 25 -o ${prefix}_as02c
            --avc_high_422_intra ${prefix}_avci)
    expect_refused("raw2bmx --xavc-intra-cbg without video" "${cbg_needs}"
        ${RAW2BMX} --regtest -t op1a --xavc-intra-cbg 600000 -f 25 -o ${prefix}_novideo.mxf -q 24 --pcm ${prefix}_audio)
    expect_refused("raw2bmx --xavc-intra-cbg with AVC-Intra 100 video" "${cbg_needs}"
        ${RAW2BMX} --regtest -t op1a --xavc-intra-cbg 600000 -f 25 -o ${prefix}_avci100.mxf
            --avci100_1080i ${prefix}_avci)
    # A refused CBG option writes no file.
    foreach(name mpeg2.mxf novideo.mxf avci100.mxf)
        if(EXISTS ${prefix}_${name})
            message(FATAL_ERROR "a refused --xavc-intra-cbg left ${prefix}_${name}")
        endif()
    endforeach()

elseif(AES3_TEST STREQUAL "delivery_refusals")
    # The delivery script's own checks, run with -n so that only the script decides. Each case is the profile and its
    # options, then the expected message.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 6 ${prefix}_video)
    set(pcm -q 24 --pcm ${prefix}_audio)
    foreach(count 6 8 10)
        set(inputs)
        foreach(i RANGE 1 ${count})
            list(APPEND inputs ${pcm})
        endforeach()
        run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_${count}.wav ${inputs})
    endforeach()
    run_command(${CREATE_TEST_ESSENCE} -t 1 -d 6 ${prefix}_audio16)
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_16bit.wav -q 16 --pcm ${prefix}_audio16)
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_44k.wav -s 44100 ${pcm})
    file(WRITE ${prefix}_text.wav "not a WAVE file\n")
    file(WRITE ${prefix}_exists.mxf "")
    set(v -v ${prefix}_video)
    set(w8 -a ${prefix}_8.wav)
    foreach(case
            "hd;${v};${w8};-f;25;-g;1250304|-g applies only to the uhd, xavc-hd, rtve-uhd, rtve-promo-uhd and rtve-com-uhd profiles"
            "uhd;${v};${w8};-f;50;-g;0|-g takes a size in bytes"
            "uhd;${v};${w8};-f;50;-g;12ab|-g takes a size in bytes"
            "xavc-hd;${v};${w8};-f;25;-g;600000|xavc-hd takes 10 audio tracks"
            "xavc-hd;${v};-a;${prefix}_10.wav;-f;30;-g;600000|xavc-hd runs at 25 or 50 fps"
            "hd;${v};${w8};-f;50|hd runs at"
            "hd;${v};${w8};-f;24000/1001|hd runs at 25 or 30000/1001"
            "hd;${v};-a;${prefix}_6.wav;-f;25|hd takes 2, 4 or 8 audio tracks, not 6"
            "hd;${v};${w8};-f;25;stray;-m;3-4;-b;20|unexpected argument: stray"
            "hd;${v};${w8};-f;25;-m;3-4|-m needs -b 16, 20 or 24"
            "hd;${v};${w8};-f;25;-b;20|-b applies only with -m"
            "hd;${v};${w8};-f;25;-e;25|-e applies only with -m"
            "hd;${v};${w8};-f;25;-m;3,3;-b;20|track 3 given twice"
            "hd;${v};${w8};-f;25;-m;7-9;-b;20|tracks 7-9 are not in a 8-channel file"
            "hd;${v};${w8};-f;25;-m;x-y;-b;20|-m takes track numbers and ranges"
            "hd;${v};${w8};-f;25;-m;05-08;-b;20|-m takes track numbers and ranges"
            "hd;${v};${w8};-f;25;-m;3-08;-b;20|-m takes track numbers and ranges"
            "hd;${v};${w8};-f;25;-m;3,03;-b;20|-m takes track numbers and ranges"
            "hd;${v};${w8};-f;25;-m;-3;-b;20|-m takes track numbers and ranges"
            "hd;${v};${w8};-f;abc|invalid frame rate: abc"
            "hd;${v};${w8};-f;25;-m;3-4;-b;20;-e;abc|invalid data frame rate: abc"
            "op1a-hd;${v};${w8};-f;48;-m;3-4;-b;20;-e;24|twice the data rate is defined for 50, 59.94 and 60 video only"
            "op1a-hd;${v};${w8};-f;25;-m;3-4;-b;20;-e;12|the video must run at the same rate or twice it"
            "op1a-hd;${v};${w8};-f;59.94;-m;3-4;-b;20;-e;30|data at 30 does not fit video at 60000/1001"
            "op1a-hd;${v};${w8};-f;59.94;-m;3-4;-b;20;-e;59.94|Dolby E has no frame rate above 30"
            "hd;${v};-a;${prefix}_text.wav;-f;25|is not a WAVE file"
            "hd;${v};-a;${prefix}_44k.wav;-f;25|must be 48 kHz"
            "op1a-hd;${v};-a;${prefix}_16bit.wav;-f;25|op1a-hd needs a 24-bit WAVE"
            "xavc-hd;${v};-a;${prefix}_16bit.wav;-f;25;-g;600000|xavc-hd needs a 24-bit WAVE"
            "hd;${v};${w8};-f;25;-R;-a;${prefix}_16bit.wav|hd needs a 24-bit WAVE"
            "ard-hdf;${v};-a;${prefix}_16bit.wav;-f;25|ard-hdf needs a 24-bit WAVE"
            "ard-xdf;${v};-a;${prefix}_16bit.wav;-f;50|ard-xdf needs a 24-bit WAVE"
            "hd;-v;${prefix}_missing;${w8};-f;25|no video file"
            "hd;${v};-a;${prefix}_missing.wav;-f;25|no audio file")
        string(REPLACE "|" ";" parts "${case}")
        list(POP_BACK parts expected)
        list(POP_FRONT parts profile)
        expect_refused("${profile} ${parts}" "${expected}"
            sh ${script} ${profile} -n -r ${RAW2BMX} -o ${prefix}_refused.mxf ${parts})
    endforeach()
    expect_refused("hd with an existing output" "output exists: ${prefix}_exists.mxf"
        sh ${script} hd -n -r ${RAW2BMX} -o ${prefix}_exists.mxf ${v} ${w8} -f 25)

    # The 59.94 family of the -e rule: data at 29.97 fits video at 29.97 (same rate) and at 59.94 (twice it, defined
    # for 59.94 video by SMPTE RDD 33 Table 4); 59.94 is accepted as a decimal and as 60000/1001.
    foreach(case
            "-f;29.97;-e;29.97|-f 30000/1001 "
            "-f;59.94;-e;29.97|-f 60000/1001 "
            "-f;60000/1001;-e;30000/1001|-f 60000/1001 ")
        string(REPLACE "|" ";" parts "${case}")
        list(POP_BACK parts expected)
        execute_process(COMMAND sh ${script} op1a-hd -n -r ${RAW2BMX} -o ${prefix}_dry.mxf ${v} ${w8} -m 3-4 -b 20 ${parts}
            OUTPUT_VARIABLE dry ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR NOT dry MATCHES "${expected}")
            message(FATAL_ERROR "op1a-hd dry run (${ret}): ${parts}: ${dry}${err}")
        endif()
    endforeach()

    # xavc-hd takes the 1920x1080 Class 100 CBG size of RDD 32 Table C.2 at 25 and 50 fps unless -g gives another.
    foreach(case
            "-f;25|--xavc-intra-cbg 559104 "
            "-f;50|--xavc-intra-cbg 559104 "
            "-f;25;-g;600000|--xavc-intra-cbg 600000 ")
        string(REPLACE "|" ";" parts "${case}")
        list(POP_BACK parts expected)
        execute_process(COMMAND sh ${script} xavc-hd -n -r ${RAW2BMX} -o ${prefix}_dry.mxf ${v} -a ${prefix}_10.wav ${parts}
            OUTPUT_VARIABLE dry ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR NOT dry MATCHES "${expected}")
            message(FATAL_ERROR "xavc-hd dry run (${ret}): ${parts}: ${dry}${err}")
        endif()
    endforeach()

elseif(AES3_TEST STREQUAL "raw2bmx_op1a_rdd32_50p")
    # At 50p the system item's timecode (User Date, CP tag 0x81, SMPTE ST 12 in ST 331 order) runs at 25 and the
    # field mark (bit 7 of the hours byte at 25) is set on the second frame of each pair (SMPTE RDD 32 5.3.3).
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a --aes-3 --kag-size-512 --system-item -f 50 -o ${prefix}.mxf
        --avci100_1080p ${prefix}_video
        -q 24 --pcm ${prefix}_audio
    )
    # The pack's Essence Container label, the zero Creation Date, then the User Date.
    string(REPEAT "00" 17 creation_date)
    set(user_date "060e2b34040101030d010301027f0100${creation_date}81")
    expect_count(${prefix}.mxf "060e2b34020501010d01030104010100" 24 "CP system items")
    expect_count(${prefix}.mxf "${user_date}00000000" 1 "first frame of pair 00:00:00:00")
    expect_count(${prefix}.mxf "${user_date}00000080" 1 "second frame of pair 00:00:00:00, field mark set")
    expect_count(${prefix}.mxf "${user_date}[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]00" 12
        "frames without field mark")
    expect_count(${prefix}.mxf "${user_date}[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]80" 12
        "frames with field mark")
    expect_count(${prefix}.mxf "060e2b34020501010d01030104010100830000395c0a" 24 "content package rate 0x0A (50, index 5)")

elseif(AES3_TEST STREQUAL "raw2bmx_op1a_rdd32_60p")
    # At 59.94p and 60p the system item's timecode runs at 30 and the field mark (bit 7 of the seconds byte at 30,
    # SMPTE ST 12-1 bit 35) is set on the second frame of each pair (SMPTE RDD 32 5.3.3 for 59.94p; ST 12-1 for 60p).
    # The picture is VC-3 1253, which raw2bmx writes in OP-1A at both rates; the field mark does not depend on it.
    run_command(${CREATE_TEST_ESSENCE} -t 40 -d 24 ${prefix}_video)
    string(REPEAT "00" 17 creation_date)
    set(user_date "060e2b34040101030d010301027f0100${creation_date}81")
    foreach(rate 60000/1001 60)
        string(REPLACE "/" "_" name ${rate})
        run_command(${RAW2BMX} --regtest -t op1a --aes-3 --kag-size-512 --system-item -f ${rate} -o ${prefix}_${name}.mxf
            --vc3_1080p_1253 ${prefix}_video
            -q 24 --pcm ${prefix}_audio
        )
        expect_count(${prefix}_${name}.mxf "${user_date}00000000" 1 "${rate}: first frame of pair 00:00:00:00")
        expect_count(${prefix}_${name}.mxf "${user_date}00800000" 1 "${rate}: second frame of pair 00:00:00:00, field mark set")
        expect_count(${prefix}_${name}.mxf "${user_date}[0-9a-f][0-9a-f][0-7][0-9a-f]0000" 12
            "${rate}: frames without field mark")
        expect_count(${prefix}_${name}.mxf "${user_date}[0-9a-f][0-9a-f][89a-f][0-9a-f]0000" 12
            "${rate}: frames with field mark")
        # Content package rate: index 6 (60) in bits 1-4, bit 0 set for the 1.001 rate.
        if(rate STREQUAL "60")
            set(cp_rate 0c)
        else()
            set(cp_rate 0d)
        endif()
        expect_count(${prefix}_${name}.mxf "060e2b34020501010d01030104010100830000395c${cp_rate}" 24
            "${rate}: content package rate 0x${cp_rate}")
    endforeach()

elseif(AES3_TEST STREQUAL "delivery_audio")
    # The delivery script's audio profile: a 4-channel WAVE becomes an OP-1A file of four frame-wrapped mono tracks
    # with no picture, tracks 1-2 Broadcast Wave elements and tracks 3-4 AES3 elements marked as 20-bit non-audio data
    # with the Dolby E Sound Essence Coding (-s).
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    set(label "060e2b34040101010402020203021c00")
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}.wav
        -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio
    )
    file(REMOVE ${prefix}.mxf)
    run_command(sh ${script} audio -r ${RAW2BMX} -o ${prefix}.mxf -a ${prefix}.wav -f 25 -m 3-4 -b 20 -e 25
        -s urn:smpte:ul:060e2b34.04010101.04020202.03021c00
    )
    expect_count(${prefix}.mxf "060e2b34040101010d01020101010900" 5
        "OP-1A labels (preface; header, index, essence and footer partition packs)")
    expect_count(${prefix}.mxf "060e2b34010201010d01030115" 0 "picture elements")
    expect_count(${prefix}.mxf "060e2b34010201010d01030116[0-9a-f][0-9a-f]01[0-9a-f][0-9a-f]" 48 "BWF sound elements")
    expect_count(${prefix}.mxf "060e2b34010201010d01030116[0-9a-f][0-9a-f]03[0-9a-f][0-9a-f]" 48 "AES3 sound elements")
    status_pattern(20 status)
    expect_count(${prefix}.mxf "${status}" 2 "20-bit non-audio channel status")
    expect_count(${prefix}.mxf "3d060010${label}" 2 "Sound Essence Coding of the marked tracks")

    # Every track carries its WAVE channel unchanged.
    run_command(${MXF2RAW} --ess-out ${prefix}_out ${prefix}.mxf)
    file(READ ${prefix}_audio in_bytes HEX)
    foreach(track 0 1 2 3)
        file(READ ${prefix}_out_a${track}.raw out_bytes HEX)
        if(NOT out_bytes STREQUAL in_bytes)
            message(FATAL_ERROR "track ${track} of the audio delivery differs from its WAVE channel")
        endif()
    endforeach()

    # Options that do not apply without video are refused, and so is -s with a video profile.
    foreach(case
            "audio;-v;${prefix}_audio;-m;3-4;-b;20|-v does not apply"
            "audio;-R|-R applies only"
            "audio;-s;urn:smpte:ul:060e2b34.04010101.04020202.03021c00|-s applies only with -m"
            "audio;-m;3-4;-b;20;-e;24|the audio profile needs the same rate"
            "hd;-v;${prefix}_audio;-m;3-4;-b;20;-s;urn:smpte:ul:060e2b34.04010101.04020202.03021c00|-s applies only to the audio profile")
        string(REPLACE "|" ";" parts "${case}")
        list(POP_BACK parts expected)
        list(POP_FRONT parts profile)
        execute_process(COMMAND sh ${script} ${profile} -n -r ${RAW2BMX} -o ${prefix}_refused.mxf -a ${prefix}.wav -f 25
                ${parts}
            OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(ret EQUAL 0 OR NOT err MATCHES "${expected}")
            message(FATAL_ERROR "${profile} ${parts} was not refused with '${expected}' (${ret}): ${err}")
        endif()
    endforeach()

elseif(AES3_TEST STREQUAL "delivery_ard")
    # The delivery script's ARD ZDF profiles. ard-hdf: an RDD 9 file with the ARD ZDF HDF settings, BT.709, the PCM
    # and Dolby E channel status of ARD_ZDF_HDF01a v1.1 and the Dolby E label on the marked tracks, with 8 (HDF01a) or
    # 16 (HDF01b) tracks at 25 fps. ard-xdf: OP1a files with 8 and 16 PCM tracks from a small XAVC Long GOP stream
    # (48 grey pictures with the stream settings of the profile), BT.709, and the refusals.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    set(label "060e2b34040101010402020203021c00")
    string(REPEAT "00" 20 zeros)
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_video)
    set(pcm8)
    foreach(channel RANGE 1 8)
        list(APPEND pcm8 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_8.wav ${pcm8})
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_16.wav ${pcm8} ${pcm8})
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_4.wav
        -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)

    file(REMOVE ${prefix}_hdf01a.mxf ${prefix}_hdf01b.mxf)
    run_command(sh ${script} ard-hdf -r ${RAW2BMX} -o ${prefix}_hdf01a.mxf -v ${prefix}_video -a ${prefix}_8.wav -f 25
        -m 7-8 -b 20)
    expect_count(${prefix}_hdf01a.mxf "0000000100000018830004${zeros}39" 2 "ARD ZDF Dolby E channel status")
    expect_count(${prefix}_hdf01a.mxf "0000000100000018850004${zeros}60" 6 "ARD ZDF PCM channel status")
    expect_count(${prefix}_hdf01a.mxf "0010${label}" 2 "Dolby E Sound Essence Coding")
    # ARD byte 2 is 0x04 whatever -b says (HDF01a): the reader decodes it as 24 bits, the maximum with the length not
    # indicated (EBU Tech 3250 byte 2).
    execute_process(COMMAND ${MXF2RAW} -i ${prefix}_hdf01a.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    string(REGEX MATCHALL "aes3_non_audio *: [0-9]+" marks "${info}")
    if(NOT ret EQUAL 0 OR NOT marks STREQUAL "aes3_non_audio       : 24;aes3_non_audio       : 24")
        message(FATAL_ERROR "ARD Dolby E tracks are not read back as 24 bits (${ret}): ${marks}")
    endif()
    # The Active Format Descriptor (3218h, bits 3-6 the code and bit 2 the 16:9 aspect ratio), 0 (undefined) unless -F
    # says otherwise.
    expect_count(${prefix}_hdf01a.mxf "3218000104" 1 "Active Format Descriptor 0")
    file(REMOVE ${prefix}_afd8.mxf)
    run_command(sh ${script} ard-hdf -r ${RAW2BMX} -o ${prefix}_afd8.mxf -v ${prefix}_video -a ${prefix}_8.wav -f 25 -F 8)
    expect_count(${prefix}_afd8.mxf "3218000144" 1 "Active Format Descriptor 8")
    # The pictures of create_test_essence are not decodable MPEG-2, and their sequence extension sets low_delay.
    set(hdf_essence "^Video stream is not present|^MPEG Low Delay Indicator")
    expect_mediainfo_profile(${prefix}_hdf01a.mxf ARD_ZDF_HDF-01a "${hdf_essence}")
    # BT.709 primaries, transfer characteristic and coding equations, once each in the picture descriptor.
    expect_count(${prefix}_hdf01a.mxf "060e2b34040101[0-9a-f][0-9a-f]0401010103030000" 1 "BT.709 colour primaries")
    expect_count(${prefix}_hdf01a.mxf "060e2b34040101[0-9a-f][0-9a-f]0401010101020000" 1 "BT.709 transfer characteristic")
    expect_count(${prefix}_hdf01a.mxf "060e2b34040101[0-9a-f][0-9a-f]0401010102020000" 1 "BT.709 coding equations")
    run_command(sh ${script} ard-hdf -r ${RAW2BMX} -o ${prefix}_hdf01b.mxf -v ${prefix}_video -a ${prefix}_16.wav -f 25)
    expect_count(${prefix}_hdf01b.mxf "0000000100000018850004${zeros}60" 16 "ARD ZDF PCM channel status, 16 tracks")
    expect_mediainfo_profile(${prefix}_hdf01b.mxf ARD_ZDF_HDF-01b "${hdf_essence}")

    execute_process(COMMAND sh ${script} ard-xdf -n -r ${RAW2BMX} -o ${prefix}_xdf.mxf -v ${prefix}_video
        -a ${prefix}_16.wav -f 50
        OUTPUT_VARIABLE dry ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0 OR NOT dry MATCHES "-t op1a --ard-zdf-xdf -f 50/1 [^\n]*--avc_high_422 ")
        message(FATAL_ERROR "ard-xdf -n (${ret}): ${dry}${err}")
    endif()
    foreach(count 8 16)
        file(REMOVE ${prefix}_xdf${count}.mxf)
        run_command(sh ${script} ard-xdf -r ${RAW2BMX} -o ${prefix}_xdf${count}.mxf
            -v ${TEST_SOURCE_DIR}/xavc_longgop_1080p50.h264 -a ${prefix}_${count}.wav -f 50)
        expect_count(${prefix}_xdf${count}.mxf "0000000100000018850000${zeros}00" ${count} "XDF PCM channel status")
        expect_count(${prefix}_xdf${count}.mxf "060e2b34040101[0-9a-f][0-9a-f]0401010101020000" 1 "XDF BT.709 transfer")
        expect_mediainfo_profile(${prefix}_xdf${count}.mxf ARD_ZDF_XDF-01 "")
    endforeach()

    foreach(case
            "ard-hdf;-a;${prefix}_8.wav;-f;50|ard-hdf runs at 25 fps"
            "ard-hdf;-a;${prefix}_4.wav;-f;25|ard-hdf takes 8"
            "ard-hdf;-a;${prefix}_8.wav;-f;25;-R|-R does not apply to the ARD ZDF profiles"
            "ard-xdf;-a;${prefix}_16.wav;-f;25|ard-xdf runs at 50 fps"
            "ard-xdf;-a;${prefix}_4.wav;-f;50|ard-xdf takes 8 or 16 audio tracks"
            "ard-xdf;-a;${prefix}_8.wav;-f;50;-F;8|-F applies only to ard-hdf"
            "ard-hdf;-a;${prefix}_8.wav;-f;25;-F;10|-F takes 0, 4, 8 or 9"
            "ard-xdf;-a;${prefix}_16.wav;-f;50;-m;1-2;-b;20|ard-xdf carries PCM tracks only")
        string(REPLACE "|" ";" parts "${case}")
        list(GET parts -1 message_text)
        list(REMOVE_AT parts -1)
        execute_process(COMMAND sh ${script} ${parts} -n -r ${RAW2BMX} -o ${prefix}_refused.mxf -v ${prefix}_video
            OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(ret EQUAL 0 OR NOT err MATCHES "${message_text}")
            message(FATAL_ERROR "not refused as expected (${ret}): ${parts}: ${err}")
        endif()
    endforeach()

elseif(AES3_TEST STREQUAL "delivery_ard_partitions")
    # ARD_ZDF_HDF01a (IRT profile, row 30): KAG 512 in every partition pack, closed and complete partitions, body
    # partitions of at most 240 frames and the index table in the footer. 250 frames of 1080i give a header, a body
    # partition of 240 frames, a body partition of 10 frames and a footer.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 250 ${prefix}_video)
    run_command(${CREATE_TEST_ESSENCE} -t 42 -d 500 ${prefix}_audio)
    set(pcm8)
    foreach(channel RANGE 1 8)
        list(APPEND pcm8 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_8.wav ${pcm8})

    file(REMOVE ${prefix}_partitions.mxf)
    run_command(sh ${script} ard-hdf -r ${RAW2BMX} -o ${prefix}_partitions.mxf -v ${prefix}_video -a ${prefix}_8.wav -f 25
        -m 7-8 -b 20)
    set(header_key "060e2b34020501010d01020101020400")
    set(body_key "060e2b34020501010d01020101030400")
    set(footer_key "060e2b34020501010d01020101040400")
    set(index_key "060e2b34025301010d01020101100100")
    set(picture_key "060e2b34010201010d01030115")
    expect_count(${prefix}_partitions.mxf "${header_key}" 1 "closed complete header partition")
    expect_count(${prefix}_partitions.mxf "${body_key}" 2 "closed complete body partitions")
    expect_count(${prefix}_partitions.mxf "${footer_key}" 1 "closed complete footer partition")
    expect_count(${prefix}_partitions.mxf "83[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]0001000[0-9a-f]00000200" 4
        "KAG 512 in every partition pack")
    expect_count(${prefix}_partitions.mxf "${picture_key}" 250 "picture elements")

    file(READ ${prefix}_partitions.mxf content HEX)
    string(FIND "${content}" "${body_key}" first_body_at)
    string(FIND "${content}" "${body_key}" second_body_at REVERSE)
    string(FIND "${content}" "${footer_key}" footer_at)
    if(first_body_at EQUAL second_body_at OR second_body_at EQUAL -1 OR first_body_at EQUAL -1)
        message(FATAL_ERROR "the two body partitions were not found")
    endif()
    # The picture elements before the second body partition are the first body partition's: 240 frames.
    string(SUBSTRING "${content}" 0 ${second_body_at} before_second_body)
    string(REGEX MATCHALL "${picture_key}" pictures_before "${before_second_body}")
    list(LENGTH pictures_before num_before)
    if(NOT num_before EQUAL 240)
        message(FATAL_ERROR "the first body partition holds ${num_before} picture elements, 240 expected")
    endif()
    # The index table segments follow the footer partition pack.
    string(SUBSTRING "${content}" ${footer_at} -1 after_footer)
    string(REGEX MATCHALL "${index_key}" index_segments "${after_footer}")
    list(LENGTH index_segments num_index)
    if(num_index LESS 1)
        message(FATAL_ERROR "no index table segment after the footer partition")
    endif()

elseif(AES3_TEST STREQUAL "delivery_anc")
    # BSkyB SMPTE 436 track (matrix row 45): op1a-hd -x FILE -X BYTES passes the ancillary frames to raw2bmx --anc.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_video)
    run_command(${CREATE_TEST_ESSENCE} -t 42 -d 24 ${prefix}_audio)
    run_command(${CREATE_TEST_ESSENCE} -t 43 -d 24 ${prefix}_anc)
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_2.wav -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)

    file(REMOVE ${prefix}_anc.mxf)
    run_command(sh ${script} op1a-hd -r ${RAW2BMX} -o ${prefix}_anc.mxf -v ${prefix}_video -a ${prefix}_2.wav -f 25
        -x ${prefix}_anc -X 24)
    execute_process(COMMAND ${MXF2RAW} -i ${prefix}_anc.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "essence_type *: ANC_Data" OR NOT info MATCHES "essence_type *: WAVE_PCM")
        message(FATAL_ERROR "the op1a-hd file with -x has no ANC_Data track (${ret}):\n${info}")
    endif()
    string(REGEX MATCHALL "essence_type *: ANC_Data" ancs "${info}")
    list(LENGTH ancs num_anc)
    if(NOT num_anc EQUAL 1)
        message(FATAL_ERROR "${num_anc} ANC_Data tracks, 1 expected:\n${info}")
    endif()

    # The option needs its pair, a file that exists and a size in bytes, and the op1a-hd profile.
    set(refuse_script sh ${script} op1a-hd -n -r ${RAW2BMX} -o ${prefix}_refused.mxf -v ${prefix}_video -a ${prefix}_2.wav -f 25)
    expect_refused("-x without -X" "-x needs -X" ${refuse_script} -x ${prefix}_anc)
    expect_refused("-X without -x" "-X needs -x" ${refuse_script} -X 24)
    expect_refused("-X 0" "-X takes a size in bytes" ${refuse_script} -x ${prefix}_anc -X 0)
    expect_refused("-x on hd" "-x and -X apply only to the op1a-hd profile"
        sh ${script} hd -n -r ${RAW2BMX} -o ${prefix}_refused.mxf -v ${prefix}_video -a ${prefix}_2.wav -f 25
        -m 1-2 -b 20 -x ${prefix}_anc -X 24)
    expect_refused("-x with a missing file" "no ancillary file" ${refuse_script} -x ${prefix}_missing -X 24)
    if(EXISTS ${prefix}_refused.mxf)
        message(FATAL_ERROR "a refused delivery left ${prefix}_refused.mxf")
    endif()

elseif(AES3_TEST STREQUAL "delivery_as11")
    # The delivery script's as11-dpp profile: an AS-11 OP1a file with AVC-Intra Class 100 1080i/25, 4 PCM tracks and
    # the AS-11 Core, UK DPP and segmentation metadata of the test/as11 files, read back by mxf2raw --as11.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    set(as11_dir "${TEST_SOURCE_DIR}/../as11")
    run_command(${CREATE_TEST_ESSENCE} -t 7 -d 24 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_4.wav
        -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_2.wav -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)
    set(pcm16)
    foreach(channel RANGE 1 16)
        list(APPEND pcm16 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_16.wav ${pcm16})
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_4_16bit.wav
        -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio)
    file(WRITE ${prefix}_other_shim.txt "ShimName: UK DPP SD\n")
    # One part from the start timecode, shorter than the 24-frame clip
    file(WRITE ${prefix}_segments.txt "1/1\t00:00:00:02 00:00:00:20\n")
    set(metadata -A ${as11_dir}/as11_core_framework.txt -U ${as11_dir}/ukdpp_framework.txt -S ${prefix}_segments.txt)

    file(REMOVE ${prefix}.mxf)
    run_command(sh ${script} as11-dpp -r ${RAW2BMX} -o ${prefix}.mxf -v ${prefix}_video -a ${prefix}_4.wav -f 25
        ${metadata})
    execute_process(COMMAND ${MXF2RAW} --info --as11 ${prefix}.mxf
        OUTPUT_VARIABLE info ERROR_VARIABLE info_err RESULT_VARIABLE ret)
    string(REGEX MATCHALL "essence_type *: WAVE_PCM" sounds "${info}")
    list(LENGTH sounds sound_count)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "shim_name *: UK DPP HD" OR NOT info MATCHES "shim_version *: 1\\.1"
       OR NOT info MATCHES "essence_type *: AVCI_100_1080i" OR NOT info MATCHES "production_number *: LDXA123B/71"
       OR NOT sound_count EQUAL 4)
        message(FATAL_ERROR "as11-dpp output (${ret}, ${sound_count} sound tracks): ${info}${info_err}")
    endif()

    # The segmentation file ("1/1", start 00:00:00:02, 20 frames) is read back as one segment of part 1 of 1 at that start
    # and duration.
    execute_process(COMMAND ${MXF2RAW} --info --as11 ${prefix}.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "Segmentation: \\(1\\)\n *Segment #0:\n *part_number *: 1\n *part_total *: 1\n *som *: 00:00:00:02\n *duration *: 00:00:00:20 \\(count='20'\\)")
        message(FATAL_ERROR "as11-dpp segmentation not read back as 1/1 at 00:00:00:02 for 20 frames (${ret}): ${info}")
    endif()

    # The 16-track layout of DPP011.
    file(REMOVE ${prefix}_16.mxf)
    run_command(sh ${script} as11-dpp -r ${RAW2BMX} -o ${prefix}_16.mxf -v ${prefix}_video -a ${prefix}_16.wav -f 25
        ${metadata})
    execute_process(COMMAND ${MXF2RAW} --info --as11 ${prefix}_16.mxf
        OUTPUT_VARIABLE info ERROR_VARIABLE info_err RESULT_VARIABLE ret)
    string(REGEX MATCHALL "essence_type *: WAVE_PCM" sounds "${info}")
    list(LENGTH sounds sound_count)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "shim_name *: UK DPP HD" OR NOT sound_count EQUAL 16)
        message(FATAL_ERROR "as11-dpp 16-track output (${ret}, ${sound_count} sound tracks): ${info}${info_err}")
    endif()

    foreach(case
            "-a;${prefix}_4.wav;-f;50;${metadata}|as11-dpp runs at 25 fps"
            "-a;${prefix}_2.wav;-f;25;${metadata}|as11-dpp takes 4 or 16 audio tracks"
            "-a;${prefix}_4_16bit.wav;-f;25;${metadata}|as11-dpp needs a 24-bit WAVE"
            "-a;${prefix}_4.wav;-f;25;-m;3-4;-b;20;${metadata}|as11-dpp carries PCM tracks only"
            "-a;${prefix}_4.wav;-f;25;-A;${as11_dir}/as11_core_framework.txt|as11-dpp needs -A, -U and -S"
            "-a;${prefix}_4.wav;-f;25;-A;${prefix}_other_shim.txt;-U;${as11_dir}/ukdpp_framework.txt;-S;${prefix}_segments.txt|ShimName must be UK DPP HD")
        string(REPLACE "|" ";" parts "${case}")
        list(GET parts -1 message_text)
        list(REMOVE_AT parts -1)
        execute_process(COMMAND sh ${script} as11-dpp ${parts} -n -r ${RAW2BMX} -o ${prefix}_refused.mxf
            -v ${prefix}_video
            OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(ret EQUAL 0 OR NOT err MATCHES "${message_text}")
            message(FATAL_ERROR "not refused as expected (${ret}): ${parts}: ${err}")
        endif()
    endforeach()
    execute_process(COMMAND sh ${script} hd -n -r ${RAW2BMX} -o ${prefix}_refused.mxf -v ${prefix}_video
        -a ${prefix}_4.wav -f 25 -A ${as11_dir}/as11_core_framework.txt
        OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(ret EQUAL 0 OR NOT err MATCHES "-A and -U apply only to as11-dpp")
        message(FATAL_ERROR "hd with -A was not refused (${ret}): ${err}")
    endif()

elseif(AES3_TEST STREQUAL "delivery_as11_x1")
    # The delivery script's as11-x1 profile (AMWA AS-11 X1 v1.0.0): an AS-11 OP1a file from a small AVC High 4:2:2 Long
    # GOP 2160p50 stream (48 grey pictures) and an 8-channel WAVE, as a stereo and a 5.1 track. Then the refusals.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    set(video ${TEST_SOURCE_DIR}/avc_longgop_2160p50.h264)
    set(pcm4)
    foreach(channel RANGE 1 4)
        list(APPEND pcm4 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_4.wav ${pcm4})
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_8.wav ${pcm4} ${pcm4})
    file(WRITE ${prefix}_segments.txt "1/1\t00:00:00:02 00:00:00:40\n")
    set(namespace "http://www.amwa.tv/projects/rules/01/block/DM_Programmes/")
    file(WRITE ${prefix}.xml "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<!-- test -->\n"
        "<pg0:Programmes_DM\n    xmlns:pg0=\"${namespace}\"/>\n")
    file(WRITE ${prefix}_other.xml "<Programmes_DM xmlns=\"http://example.com/\"/>\n")
    file(WRITE ${prefix}_root.xml "<Other xmlns=\"${namespace}\"/>\n")
    string(REPEAT " " 65535 spaces)
    file(WRITE ${prefix}_long.xml "<Programmes_DM xmlns=\"${namespace}\"/>${spaces}\n")
    execute_process(COMMAND sh -c "printf '\\357\\273\\277' | cat - '${prefix}.xml' >'${prefix}_bom.xml'")

    set(stereo "0\nchL, chan=0\nchR, chan=1\nsgST, lang=en # stereo\nggMPg\n")
    set(surround "\n1\nchL, chan=0\nchR, chan=1\nchC, chan=2\nchLFE, chan=3\nchLs, chan=4\nchRs, chan=5\nsg51, lang=en\nggMPg\n")
    file(WRITE ${prefix}_labels.txt "${stereo}${surround}")
    file(WRITE ${prefix}_stereo.txt "${stereo}")
    string(REPLACE "chR, chan=1\nchC, chan=2" "chC, chan=1\nchR, chan=2" other_order "${stereo}${surround}")
    file(WRITE ${prefix}_order.txt "${other_order}")
    string(REPLACE "sgST, lang=en" "sgST" text "${stereo}${surround}")
    file(WRITE ${prefix}_nolang.txt "${text}")
    string(REPLACE "sg51, lang=en\nggMPg" "sg51, lang=en" text "${stereo}${surround}")
    file(WRITE ${prefix}_nogroup.txt "${text}")
    string(REPLACE "chRs, chan=5" "chRs, chan=6" text "${stereo}${surround}")
    file(WRITE ${prefix}_gap.txt "${text}")
    string(REPLACE "chRs, chan=5" "chRs, chan=5, lang=en" text "${stereo}${surround}")
    file(WRITE ${prefix}_chlang.txt "${text}")

    set(xml -D ${prefix}.xml)
    set(rest -S ${prefix}_segments.txt)
    set(metadata ${xml} -L ${prefix}_labels.txt ${rest})
    find_program(PYTHON3 python3)
    foreach(case "hlg;1;0b" "pq;0;0a" "sdr;0;09")
        list(GET case 0 transfer)
        list(GET case 1 mode)
        list(GET case 2 transfer_byte)
        set(output ${prefix}_${transfer}.mxf)
        file(REMOVE ${output})
        run_command(sh ${script} as11-x1 -r ${RAW2BMX} -o ${output} -v ${video} -a ${prefix}_8.wav -f 50 ${metadata}
            -T ${transfer} -l ${mode})
        expect_count(${output} "060e2b34040101[0-9a-f][0-9a-f]0401010103040000" 1
            "BT.2020 colour primaries")
        expect_count(${output} "060e2b34040101[0-9a-f][0-9a-f]0401010101${transfer_byte}0000" 1 "${transfer} transfer characteristic")
        expect_count(${output} "060e2b34040101[0-9a-f][0-9a-f]0401010102060000" 1 "BT.2020 coding equations")
        execute_process(COMMAND ${MXF2RAW} --info --as11 --mca-detail ${output}
            OUTPUT_VARIABLE info ERROR_VARIABLE info_err RESULT_VARIABLE ret)
        string(REGEX MATCHALL "channel_assignment *: urn:smpte:ul:060e2b34.04010101.0d010801.020[1-9]0000" modes "${info}")
        string(REGEX MATCHALL "channel_count *: [0-9]+" counts "${info}")
        string(REGEX REPLACE "[^0-9;]" "" counts "${counts}")
        list(LENGTH modes mode_count)
        list(REMOVE_DUPLICATES modes)
        math(EXPR mode_byte "${mode} + 1")
        if(NOT ret EQUAL 0 OR NOT counts STREQUAL "2;6" OR NOT mode_count EQUAL 2 OR NOT modes MATCHES "020${mode_byte}0000$"
           OR NOT info MATCHES "essence_type *: AVC_High_422" OR NOT info MATCHES "stored_width *: 3840"
           OR NOT info MATCHES "channel_summary *: chL; chR\n" OR NOT info MATCHES "channel_summary *: chL; chR; chC; chLFE; chLs; chRs\n"
           OR NOT info MATCHES "description *: ${namespace}" OR NOT info MATCHES "generic_stream *: false"
           OR NOT info MATCHES "spec_identifier *: urn:smpte:ul:060e2b34.04010101.0d010801.05010000"
           OR NOT info MATCHES "som *: 00:00:00:02\n *duration *: 00:00:00:40")
            message(FATAL_ERROR "as11-x1 ${transfer} (${ret}, channels ${counts}, ${modes}): ${info}${info_err}")
        endif()
        if(PYTHON3)
            run_command(${PYTHON3} ${TEST_SOURCE_DIR}/../../tools/smpte_check/mxf_smpte_check.py --profile as11-x1 ${output})
        endif()
        expect_read_ok(${output})
    endforeach()

    foreach(case
            "-a;${prefix}_8.wav;-f;30;${metadata};-T;hlg|as11-x1 runs at 25 or 50 fps"
            "-a;${prefix}_4.wav;-f;50;${metadata};-T;hlg|the labels are for 8 channels, the WAVE has 4"
            "-a;${prefix}_8.wav;-f;50;${metadata}|as11-x1 needs -D, -L, -S and -T"
            "-a;${prefix}_8.wav;-f;50;${metadata};-T;bt709|-T takes pq, hlg or sdr"
            "-a;${prefix}_8.wav;-f;50;${metadata};-T;hlg;-l;2|audio layout mode 0 or 1"
            "-a;${prefix}_8.wav;-f;50;${metadata};-T;hlg;-m;1-2;-b;20|as11-x1 carries PCM tracks only"
            "-a;${prefix}_8.wav;-f;50;${metadata};-T;hlg;-R|-R does not apply to as11-x1"
            "-a;${prefix}_8.wav;-f;50;${metadata};-T;hlg;-A;${prefix}.xml|-A and -U apply only to as11-dpp"
            "-a;${prefix}_8.wav;-f;50;-D;${prefix}_missing.xml;-L;${prefix}_labels.txt;${rest};-T;hlg|no metadata file"
            "-a;${prefix}_8.wav;-f;50;-D;${prefix}_other.xml;-L;${prefix}_labels.txt;${rest};-T;hlg|not in the AMWA DM_Programmes namespace"
            "-a;${prefix}_8.wav;-f;50;-D;${prefix}_root.xml;-L;${prefix}_labels.txt;${rest};-T;hlg|root element must be Programmes_DM"
            "-a;${prefix}_8.wav;-f;50;-D;${prefix}_long.xml;-L;${prefix}_labels.txt;${rest};-T;hlg|at most 65535 fit"
            "-a;${prefix}_8.wav;-f;50;-D;${prefix}_bom.xml;-L;${prefix}_labels.txt;${rest};-T;hlg|byte-order mark"
            "-a;${prefix}_8.wav;-f;50;${xml};-L;${prefix}_stereo.txt;${rest};-T;hlg|the labels are for 2 channels, the WAVE has 8"
            "-a;${prefix}_8.wav;-f;50;${xml};-L;${prefix}_order.txt;${rest};-T;hlg;-l;1|track 1 must be sg51"
            "-a;${prefix}_8.wav;-f;50;${xml};-L;${prefix}_nolang.txt;${rest};-T;hlg|track 0: sgST has no lang"
            "-a;${prefix}_8.wav;-f;50;${xml};-L;${prefix}_nogroup.txt;${rest};-T;hlg|track 1 has no group of soundfield groups"
            "-a;${prefix}_8.wav;-f;50;${xml};-L;${prefix}_gap.txt;${rest};-T;hlg|track 1: chan must number its 6 channels from 0"
            "-a;${prefix}_8.wav;-f;50;${xml};-L;${prefix}_chlang.txt;${rest};-T;hlg|not on chRs")
        string(REPLACE "|" ";" parts "${case}")
        list(GET parts -1 message_text)
        list(REMOVE_AT parts -1)
        expect_refused("as11-x1 ${message_text}" "${message_text}"
            sh ${script} as11-x1 -n ${parts} -r ${RAW2BMX} -o ${prefix}_refused.mxf -v ${video})
    endforeach()
    # Layout mode 0 sets no channel order, so the other order passes there.
    run_command(sh ${script} as11-x1 -n -a ${prefix}_8.wav -f 50 ${xml} -L ${prefix}_order.txt ${rest} -T hlg -r ${RAW2BMX}
        -o ${prefix}_refused.mxf -v ${video})
    expect_refused("-D on hd" "-D, -L, -T and -l apply only to as11-x1"
        sh ${script} hd -n -r ${RAW2BMX} -o ${prefix}_refused.mxf -v ${video} -a ${prefix}_8.wav -f 25 ${xml})
    expect_refused("-S on hd" "-S applies only to as11-dpp and as11-x1"
        sh ${script} hd -n -r ${RAW2BMX} -o ${prefix}_refused.mxf -v ${video} -a ${prefix}_8.wav -f 25 ${rest})

elseif(AES3_TEST STREQUAL "delivery_rtve")
    # The delivery script's RTVE profiles (RTVE technical specification of 07/07/2026). rtve-hd: RDD 9 at 25 fps with
    # 8 tracks, the castilian layout (Dolby E on 5-8) and the co-official one (Dolby E on 3-8), BT.709. rtve-uhd: the
    # RDD 32 structure at 50 fps with 16 tracks (5-14 the Dolby Atmos 5.1.4 bed in PCM) and Dolby E on 3-4 at 25,
    # BT.2020 and HLG. Then the refusals, and the Dolby E rate limit of every profile.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    status_pattern(20 status20)
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_hd_video)
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 48 ${prefix}_uhd_video)
    set(pcm4)
    foreach(channel RANGE 1 4)
        list(APPEND pcm4 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_4.wav ${pcm4})
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_8.wav ${pcm4} ${pcm4})
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_16.wav ${pcm4} ${pcm4} ${pcm4} ${pcm4})
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_8_16bit.wav
        -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio
        -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio -q 16 --pcm ${prefix}_audio)
    set(hd -v ${prefix}_hd_video -a ${prefix}_8.wav -f 25)
    set(uhd -v ${prefix}_uhd_video -a ${prefix}_16.wav -f 50)

    file(REMOVE ${prefix}_hd_castilian.mxf ${prefix}_hd_co_official.mxf ${prefix}_uhd.mxf)
    run_command(sh ${script} rtve-hd -r ${RAW2BMX} -o ${prefix}_hd_castilian.mxf ${hd} -m 5-8 -b 20 -e 25)
    expect_count(${prefix}_hd_castilian.mxf "${status20}" 4 "rtve-hd castilian Dolby E channel status")
    run_command(sh ${script} rtve-hd -r ${RAW2BMX} -o ${prefix}_hd_co_official.mxf ${hd} -m 3-8 -b 20 -e 25)
    expect_count(${prefix}_hd_co_official.mxf "${status20}" 6 "rtve-hd co-official Dolby E channel status")
    run_command(sh ${script} rtve-uhd -r ${RAW2BMX} -o ${prefix}_uhd.mxf ${uhd} -m 3-4 -b 20 -e 25)
    expect_count(${prefix}_uhd.mxf "${status20}" 2 "rtve-uhd Dolby E channel status")
    execute_process(COMMAND ${MXF2RAW} --info ${prefix}_uhd.mxf
        OUTPUT_VARIABLE info ERROR_VARIABLE info_err RESULT_VARIABLE ret)
    string(REGEX MATCHALL "essence_type *: WAVE_PCM" sounds "${info}")
    list(LENGTH sounds sound_count)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "essence_type *: AVC_High_422_Intra" OR NOT sound_count EQUAL 16)
        message(FATAL_ERROR "rtve-uhd output (${ret}, ${sound_count} sound tracks): ${info}${info_err}")
    endif()

    # RTVE package timecode: the start is 00:00:00:00 and both packages carry a timecode component (RTVE 24 asks
    # for a timecode track, the material and file source packages each have one).
    foreach(file ${prefix}_hd_castilian.mxf ${prefix}_uhd.mxf)
        execute_process(COMMAND ${MXF2RAW} --info ${file} OUTPUT_VARIABLE tc_info RESULT_VARIABLE tc_ret)
        if(NOT tc_ret EQUAL 0 OR NOT tc_info MATCHES "material *: 00:00:00:00\n")
            message(FATAL_ERROR "${file}: start timecode is not 00:00:00:00: ${tc_info}")
        endif()
    endforeach()
    expect_count(${prefix}_hd_castilian.mxf "060e2b34025301010d01010101011400" 2 "rtve-hd timecode components")
    expect_count(${prefix}_uhd.mxf "060e2b34025301010d01010101011400" 2 "rtve-uhd timecode components")

    foreach(case
            "rtve-hd;${hd};-m;5-8;-b;20;-e;25|-t rdd9 -f 25/1 [^\n]*--color-prim bt709 --coding-eq bt709 --transfer-ch bt709 --mpeg2lg_422p_hl_1080i "
            "rtve-uhd;${uhd};-m;3-4;-b;20;-e;25|-t op1a --aes-3 --kag-size-512 --system-item -f 50/1 [^\n]*--color-prim bt2020 --coding-eq bt2020 --transfer-ch hlg --avc_high_422_intra "
            # uhd itself passes the same RDD 32 options, and no colour option without -R.
            "uhd;${uhd};-m;3-4;-b;20;-e;25|-t op1a --aes-3 --kag-size-512 --system-item -f 50/1 [^\n]* --avc_high_422_intra ")
        string(REPLACE "|" ";" parts "${case}")
        list(GET parts -1 expected)
        list(REMOVE_AT parts -1)
        execute_process(COMMAND sh ${script} ${parts} -n -r ${RAW2BMX} -o ${prefix}_dry.mxf
            OUTPUT_VARIABLE dry ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR NOT dry MATCHES "${expected}")
            message(FATAL_ERROR "dry run (${ret}): ${parts}: ${dry}${err}")
        endif()
        list(GET parts 0 profile)
        if(profile STREQUAL "uhd" AND dry MATCHES "--color-prim|--coding-eq|--transfer-ch")
            message(FATAL_ERROR "uhd without -R passes a colour option: ${dry}")
        endif()
    endforeach()

    foreach(case
            "rtve-hd;-v;${prefix}_hd_video;-a;${prefix}_4.wav;-f;25|rtve-hd takes 8 audio tracks"
            "rtve-hd;-v;${prefix}_hd_video;-a;${prefix}_8_16bit.wav;-f;25|rtve-hd needs a 24-bit WAVE"
            "rtve-hd;-v;${prefix}_hd_video;-a;${prefix}_8.wav;-f;30000/1001|rtve-hd runs at 25 fps"
            "rtve-hd;${hd}|give -m 5-8 or -m 3-8"
            "rtve-hd;${hd};-m;1-2;-b;20;-e;25|give -m 5-8 or -m 3-8"
            "rtve-hd;${hd};-m;5;-b;20;-e;25|give -m 5-8 or -m 3-8"
            "rtve-hd;${hd};-m;3-4,7-8;-b;20;-e;25|Dolby E goes only on tracks 5-8"
            "rtve-hd;${hd};-m;4-7;-b;20;-e;25|Dolby E goes only on tracks 5-8"
            "rtve-hd;${hd};-m;5-8;-b;24;-e;25|Dolby E is 20 bits"
            "rtve-hd;${hd};-m;5-8;-b;20|give -e 25"
            "rtve-hd;${hd};-m;5-8;-b;20;-e;25;-t;10:00:00:00|the timecode starts at 00:00:00:00"
            "rtve-hd;${hd};-R|applies the RTVE settings itself"
            "rtve-uhd;-v;${prefix}_uhd_video;-a;${prefix}_8.wav;-f;50|rtve-uhd takes 16 audio tracks"
            "rtve-uhd;-v;${prefix}_uhd_video;-a;${prefix}_16.wav;-f;25|rtve-uhd runs at 50 fps"
            "rtve-uhd;-v;${prefix}_uhd_video;-a;${prefix}_8_16bit.wav;-f;50|rtve-uhd needs a 24-bit WAVE"
            "rtve-uhd;${uhd}|give -m 3-4"
            "rtve-uhd;${uhd};-m;5-6;-b;20;-e;25|Dolby E goes only on tracks 3-4"
            "rtve-uhd;${uhd};-m;3-4;-b;20|give -e 25"
            "rtve-uhd;${uhd};-m;3-4;-b;20;-e;25;-t;01:00:00:00|the timecode starts at 00:00:00:00"
            "rtve-uhd;${uhd};-m;3-4;-b;20;-e;50|Dolby E has no frame rate above 30"
            "uhd;${uhd};-m;3-4;-b;20;-e;50|Dolby E has no frame rate above 30"
            "audio;-a;${prefix}_16.wav;-f;60;-m;3-4;-b;20;-e;60|Dolby E has no frame rate above 30")
        string(REPLACE "|" ";" parts "${case}")
        list(GET parts -1 message_text)
        list(REMOVE_AT parts -1)
        execute_process(COMMAND sh ${script} ${parts} -n -r ${RAW2BMX} -o ${prefix}_refused.mxf
            OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(ret EQUAL 0 OR NOT err MATCHES "${message_text}")
            message(FATAL_ERROR "not refused as expected (${ret}): ${parts}: ${err}")
        endif()
    endforeach()

elseif(AES3_TEST STREQUAL "delivery_ed2")
    # The delivery script's ed2 profile: a 4-channel WAVE becomes two OP-Atom files, one per AES3 pair, each with the
    # OP-Atom label (ST 390), no picture, the Dolby E Sound Essence Coding, the non-audio channel status of the -b word
    # length on both channels, and the samples of its own pair. Channels 1-2 hold "abc" samples and channels 3-4 "xyz".
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    set(label "060e2b34040101010402020203021c00")
    file(SIZE ${prefix}_audio audio_size)
    math(EXPR samples "${audio_size} / 3")
    math(EXPR pair_samples "2 * ${samples}")
    string(REPEAT "abc" ${samples} first_text)
    string(REPEAT "xyz" ${samples} second_text)
    file(WRITE ${prefix}_first "${first_text}")
    file(WRITE ${prefix}_second "${second_text}")
    string(REPEAT "abc" ${pair_samples} first_pair_text)
    string(REPEAT "xyz" ${pair_samples} second_pair_text)
    file(WRITE ${prefix}_first_pair "${first_pair_text}")
    file(WRITE ${prefix}_second_pair "${second_pair_text}")
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}.wav
        -q 24 --pcm ${prefix}_first -q 24 --pcm ${prefix}_first -q 24 --pcm ${prefix}_second -q 24 --pcm ${prefix}_second
    )
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_16.wav
        -q 16 --pcm ${prefix}_first -q 16 --pcm ${prefix}_first -q 16 --pcm ${prefix}_second -q 16 --pcm ${prefix}_second
    )

    foreach(bits 16 20 24)
        file(REMOVE ${prefix}_b${bits}_AES1.mxf ${prefix}_b${bits}_AES2.mxf)
        run_command(sh ${script} ed2 -r ${RAW2BMX} -o ${prefix}_b${bits}.mxf -a ${prefix}.wav -b ${bits})
        status_pattern(${bits} status)
        string(SUBSTRING "${status}" 16 -1 status_entry)
        foreach(pair 1 2)
            set(file ${prefix}_b${bits}_AES${pair}.mxf)
            expect_count(${file} "060e2b34040101020d01020110000000" 4
                "OP-Atom labels (preface; header, essence and footer partition packs)")
            expect_count(${file} "060e2b34010201010d01030115" 0 "picture elements")
            expect_count(${file} "3d060010${label}" 1 "Sound Essence Coding")
            expect_count(${file} "0000000200000018${status_entry}${status_entry}" 1
                "${bits}-bit non-audio channel status on both channels")
        endforeach()
    endforeach()

    # Each file carries its own pair: the samples of channels 1-2 in AES1 and of channels 3-4 in AES2.
    foreach(pair 1 2)
        run_command(${MXF2RAW} --ess-out ${prefix}_out${pair} ${prefix}_b24_AES${pair}.mxf)
    endforeach()
    file(READ ${prefix}_first_pair expected_first HEX)
    file(READ ${prefix}_second_pair expected_second HEX)
    file(READ ${prefix}_out1_a0.raw out_first HEX)
    file(READ ${prefix}_out2_a0.raw out_second HEX)
    if(NOT out_first STREQUAL expected_first OR NOT out_second STREQUAL expected_second)
        message(FATAL_ERROR "the ed2 files do not hold the samples of their own channel pair")
    endif()

    # The ST 337 sync words survive the wrap at each word length. A synthetic burst start (Pa on the first channel of a
    # pair, Pb on the second, as ST 337 4 lays them on the two subframes) is placed in the upper bits of 24-bit samples:
    # 16 bits as Pa F872 Pb 4E1F shifted by 8, 20 bits as 6F872 and 54E1F shifted by 4, 24 bits as 96F872 and A54E1F.
    # Both pairs of the delivery must start with their pair's Pa Pb in the extracted samples, byte for byte.
    string(REPEAT "\\000\\000\\000" 1919 sync_zeros)
    set(pa_16 "\\000\\162\\370")
    set(pb_16 "\\000\\037\\116")
    set(pa_20 "\\040\\207\\157")
    set(pb_20 "\\360\\341\\124")
    set(pa_24 "\\162\\370\\226")
    set(pb_24 "\\037\\116\\245")
    set(hex_16 "0072f8001f4e")
    set(hex_20 "20876ff0e154")
    set(hex_24 "72f8961f4ea5")
    foreach(bits 16 20 24)
        execute_process(COMMAND printf "${pa_${bits}}${sync_zeros}" OUTPUT_FILE ${prefix}_pa${bits}.raw RESULT_VARIABLE ret)
        execute_process(COMMAND printf "${pb_${bits}}${sync_zeros}" OUTPUT_FILE ${prefix}_pb${bits}.raw RESULT_VARIABLE ret2)
        if(NOT ret EQUAL 0 OR NOT ret2 EQUAL 0)
            message(FATAL_ERROR "printf could not write the ${bits}-bit synthetic burst")
        endif()
        run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_sync${bits}.wav
            -q 24 --pcm ${prefix}_pa${bits}.raw -q 24 --pcm ${prefix}_pb${bits}.raw
            -q 24 --pcm ${prefix}_pa${bits}.raw -q 24 --pcm ${prefix}_pb${bits}.raw
        )
        file(REMOVE ${prefix}_sync${bits}_AES1.mxf ${prefix}_sync${bits}_AES2.mxf)
        run_command(sh ${script} ed2 -r ${RAW2BMX} -o ${prefix}_sync${bits}.mxf -a ${prefix}_sync${bits}.wav -b ${bits})
        foreach(pair 1 2)
            run_command(${MXF2RAW} --ess-out ${prefix}_sync${bits}_out${pair} ${prefix}_sync${bits}_AES${pair}.mxf)
            file(READ ${prefix}_sync${bits}_out${pair}_a0.raw burst HEX)
            string(SUBSTRING "${burst}" 0 12 burst_start)
            if(NOT burst_start STREQUAL hex_${bits})
                message(FATAL_ERROR "${bits}-bit ST 337 sync words of pair ${pair}: ${burst_start}, expected ${hex_${bits}}")
            endif()
            # Only this word length's sync words: the other two lengths' Pa Pb do not start the pair
            foreach(other 16 20 24)
                if(NOT other EQUAL bits AND burst_start STREQUAL hex_${other})
                    message(FATAL_ERROR "${bits}-bit burst of pair ${pair} reads as ${other}-bit")
                endif()
            endforeach()
        endforeach()
    endforeach()

    # The timecode tracks run at the frame rate, here the default 25: the duration is the sound's in frames.
    math(EXPR frames "(${samples} * 25 + 47999) / 48000")
    hex_value(${frames} 8 frames_hex)
    expect_count(${prefix}_b24_AES1.mxf "4b01000800000019" 2 "timecode tracks at 25 Hz")
    expect_count(${prefix}_b24_AES1.mxf "0202000800000000${frames_hex}" 4 "timecode durations in frames")

    # -n prints the two commands and writes nothing.
    file(REMOVE ${prefix}_dry_AES1.mxf ${prefix}_dry_AES2.mxf)
    execute_process(COMMAND sh ${script} ed2 -n -r ${RAW2BMX} -o ${prefix}_dry.mxf -a ${prefix}.wav -b 20
        OUTPUT_VARIABLE dry ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0
       OR NOT dry MATCHES "--opatom -o [^\n]*_dry_AES1.mxf --track-map 0,1 --aes3-non-audio 20 --sound-coding urn:smpte:ul:060e2b34\\.04010101\\.04020202\\.03021c00"
       OR NOT dry MATCHES "--opatom -o [^\n]*_dry_AES2.mxf --track-map 2,3 --aes3-non-audio 20 --sound-coding urn:smpte:ul:060e2b34\\.04010101\\.04020202\\.03021c00"
       OR EXISTS ${prefix}_dry_AES1.mxf OR EXISTS ${prefix}_dry_AES2.mxf)
        message(FATAL_ERROR "ed2 -n (${ret}): ${dry}${err}")
    endif()

    # A 16-bit WAVE takes -b 16 and is refused for -b 20.
    execute_process(COMMAND sh ${script} ed2 -n -r ${RAW2BMX} -o ${prefix}_16.mxf -a ${prefix}_16.wav -b 16
        OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
    if(NOT ret EQUAL 0)
        message(FATAL_ERROR "ed2 -b 16 with a 16-bit WAVE was refused (${ret}): ${err}")
    endif()

    # Every option that does not apply, a wrong channel count or word length, an output name without .mxf, an
    # existing output and a WAVE too narrow for -b are refused.
    file(WRITE ${prefix}_exists_AES2.mxf "")
    foreach(case
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-v;${prefix}_first|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-f;25|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-m;3-4|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-e;25|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-s;urn:smpte:ul:${label}|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-g;1250304|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-t;01:00:00:00|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-R|ed2 takes no"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav|ed2 needs -b"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;12|ed2 needs -b"
            "-o;${prefix}_refused;-a;${prefix}.wav;-b;24|ed2 output must end in .mxf"
            "-o;${prefix}_exists.mxf;-a;${prefix}.wav;-b;24|output exists"
            "-o;${prefix}_refused.mxf;-a;${prefix}.wav;-b;24;-c;2|ed2 takes a 4-channel WAVE"
            "-o;${prefix}_refused.mxf;-a;${prefix}_16.wav;-b;20|does not fit the 16-bit WAVE")
        string(REPLACE "|" ";" parts "${case}")
        list(POP_BACK parts expected)
        execute_process(COMMAND sh ${script} ed2 -n -r ${RAW2BMX} ${parts}
            OUTPUT_QUIET ERROR_VARIABLE err RESULT_VARIABLE ret)
        if(ret EQUAL 0 OR NOT err MATCHES "${expected}")
            message(FATAL_ERROR "ed2 ${parts} was not refused with '${expected}' (${ret}): ${err}")
        endif()
    endforeach()

elseif(AES3_TEST STREQUAL "delivery_hd")
    # The delivery script's hd and op1a-hd profiles write a file (CBC section 8.4 and the BSkyB specification): hd with
    # 2 tracks and -R, hd with 8 tracks of which 3-8 are Dolby E at 20 bits, and op1a-hd with the 12 tracks of the BSkyB tape
    # layout, Dolby E on 3-10. Each file is read back with mxf2raw: one MPEG-2 422P@HL 1080i picture track, the sound
    # tracks and, for the marked ones, the AES3 non-audio channel status.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    status_pattern(20 status20)
    # Type 63 sets the frame rate and marker bits of the MPEG-2 headers, which type 14 leaves at 0, so ffprobe can decode it.
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_video)
    set(pcm -q 24 --pcm ${prefix}_audio)
    foreach(count 2 8 12)
        set(inputs)
        foreach(i RANGE 1 ${count})
            list(APPEND inputs ${pcm})
        endforeach()
        run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_${count}.wav ${inputs})
    endforeach()

    function(expect_tracks file sounds)
        execute_process(COMMAND ${MXF2RAW} --info ${file}
            OUTPUT_VARIABLE info ERROR_VARIABLE info_err RESULT_VARIABLE ret)
        string(REGEX MATCHALL "essence_type *: WAVE_PCM" found "${info}")
        list(LENGTH found sound_count)
        if(NOT ret EQUAL 0 OR NOT info MATCHES "essence_type *: MPEG_2_Long_GOP_422P_HL_1080i" OR NOT sound_count EQUAL ${sounds})
            message(FATAL_ERROR "${file} (${ret}, ${sound_count} sound tracks, ${sounds} expected): ${info}${info_err}")
        endif()
    endfunction()

    # Colour labels of the picture descriptor (SMPTE ST 377-1): primaries, transfer characteristic and coding equations,
    # with the registry version byte left open. -R writes all three as BT.709 (RTVE 1.2). Without -R the script writes
    # none; raw2bmx still maps the transfer and coding equations from the MPEG-2 sequence display extension of the
    # stream, and writes no primaries.
    function(expect_colour file primaries transfer coding what)
        file(READ "${file}" content HEX)
        foreach(label primaries transfer coding)
            string(REGEX MATCHALL "${bt709_${label}}" matches "${content}")
            list(LENGTH matches count)
            if(NOT count EQUAL ${${label}})
                message(FATAL_ERROR "${file}: ${what}: ${count} BT.709 ${label} labels, ${${label}} expected")
            endif()
        endforeach()
    endfunction()

    # The start timecode of the material package, as mxf2raw prints it.
    function(expect_timecode file timecode)
        execute_process(COMMAND ${MXF2RAW} --info ${file} OUTPUT_VARIABLE info RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0 OR NOT info MATCHES "material *: ${timecode}\n")
            message(FATAL_ERROR "${file}: start timecode ${timecode} not found: ${info}")
        endif()
    endfunction()

    set(bt709_primaries "060e2b34040101[0-9a-f][0-9a-f]0401010103030000")
    set(bt709_transfer "060e2b34040101[0-9a-f][0-9a-f]0401010101020000")
    set(bt709_coding "060e2b34040101[0-9a-f][0-9a-f]0401010102020000")

    file(REMOVE ${prefix}_hd2.mxf ${prefix}_hd8.mxf ${prefix}_op1a_hd12.mxf ${prefix}_hd8_tc.mxf)
    run_command(sh ${script} hd -r ${RAW2BMX} -o ${prefix}_hd2.mxf -v ${prefix}_video -a ${prefix}_2.wav -f 25 -R)
    expect_tracks(${prefix}_hd2.mxf 2)
    expect_count(${prefix}_hd2.mxf "${status20}" 0 "hd with no marked track")
    expect_colour(${prefix}_hd2.mxf 1 1 1 "hd -R BT.709 colour")
    expect_timecode(${prefix}_hd2.mxf "00:00:00:00")
    expect_read_ok(${prefix}_hd2.mxf)
    # CBC: 24-bit linear PCM at 48 kHz, one channel per track (block align 3 bytes, channel count 1 on both tracks).
    execute_process(COMMAND ${MXF2RAW} -i ${prefix}_hd2.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    string(REGEX MATCHALL "sampling_rate *: 48000/1" rates "${info}")
    string(REGEX MATCHALL "block_align *: 3\n" aligns "${info}")
    string(REGEX MATCHALL "channel_count *: 1\n" channels "${info}")
    list(LENGTH rates num_rates)
    list(LENGTH aligns num_aligns)
    list(LENGTH channels num_channels)
    if(NOT ret EQUAL 0 OR NOT num_rates EQUAL 2 OR NOT num_aligns EQUAL 2 OR NOT num_channels EQUAL 2)
        message(FATAL_ERROR "hd -R sound format (${ret}): ${num_rates} at 48 kHz, ${num_aligns} at 3 bytes, "
                            "${num_channels} mono, 2 each expected")
    endif()

    run_command(sh ${script} hd -r ${RAW2BMX} -o ${prefix}_hd8.mxf -v ${prefix}_video -a ${prefix}_8.wav -f 25 -m 3-8 -b 20 -e 25)
    expect_tracks(${prefix}_hd8.mxf 8)
    expect_count(${prefix}_hd8.mxf "${status20}" 6 "hd Dolby E channel status on tracks 3-8")
    expect_colour(${prefix}_hd8.mxf 0 1 1 "hd without -R")
    expect_timecode(${prefix}_hd8.mxf "00:00:00:00")
    expect_read_ok(${prefix}_hd8.mxf)

    # A start timecode other than zero is written when the profile allows it (not with -R, which takes 00:00:00:00).
    run_command(sh ${script} hd -r ${RAW2BMX} -o ${prefix}_hd8_tc.mxf -v ${prefix}_video -a ${prefix}_8.wav -f 25 -m 3-8 -b 20 -e 25
        -t 10:00:00:00)
    expect_timecode(${prefix}_hd8_tc.mxf "10:00:00:00")

    # hd at 30000/1001 (29.97p/59.94i, RDD 9 Annex C) with Dolby E at the same rate.
    file(REMOVE ${prefix}_hd8_2997.mxf)
    run_command(sh ${script} hd -r ${RAW2BMX} -o ${prefix}_hd8_2997.mxf -v ${prefix}_video -a ${prefix}_8.wav -f 30000/1001
        -m 3-8 -b 20 -e 30000/1001)
    expect_tracks(${prefix}_hd8_2997.mxf 8)
    expect_count(${prefix}_hd8_2997.mxf "${status20}" 6 "hd at 30000/1001: Dolby E channel status on tracks 3-8")
    execute_process(COMMAND ${MXF2RAW} --info ${prefix}_hd8_2997.mxf OUTPUT_VARIABLE info)
    string(REGEX MATCHALL "edit_rate *: [0-9/]+" rates "${info}")
    list(REMOVE_DUPLICATES rates)
    if(NOT rates MATCHES "^edit_rate *: 30000/1001$")
        message(FATAL_ERROR "hd at 30000/1001: edit rates ${rates}")
    endif()

    run_command(sh ${script} op1a-hd -r ${RAW2BMX} -o ${prefix}_op1a_hd12.mxf -v ${prefix}_video -a ${prefix}_12.wav -f 25 -R
        -m 3-10 -b 20 -e 25)
    expect_tracks(${prefix}_op1a_hd12.mxf 12)
    expect_count(${prefix}_op1a_hd12.mxf "${status20}" 8 "op1a-hd Dolby E channel status on tracks 3-10")
    expect_colour(${prefix}_op1a_hd12.mxf 1 1 1 "op1a-hd -R BT.709 colour")
    expect_timecode(${prefix}_op1a_hd12.mxf "00:00:00:00")
    expect_read_ok(${prefix}_op1a_hd12.mxf)

    # RF64 and BW64 input (EBU Tech 3306, ITU-R BS.2088): the 2-track WAVE is copied and its header patched in place.
    # The RIFF id becomes RF64 or BW64 with size 0xFFFFFFFF, the JUNK chunk that bmx reserves becomes the ds64 chunk
    # (RIFF size, data size, sample count) and the data chunk size becomes 0xFFFFFFFF.
    function(le_escape value bytes out_var)
        set(escaped "")
        foreach(i RANGE 1 ${bytes})
            math(EXPR byte "${value} % 256")
            math(EXPR value "${value} / 256")
            math(EXPR d1 "${byte} / 64")
            math(EXPR d2 "(${byte} / 8) % 8")
            math(EXPR d3 "${byte} % 8")
            string(APPEND escaped "\\${d1}${d2}${d3}")
        endforeach()
        set(${out_var} "${escaped}" PARENT_SCOPE)
    endfunction()

    function(patch_bytes file offset escaped)
        execute_process(COMMAND sh -c "printf '${escaped}' | dd of='${file}' bs=1 seek=${offset} conv=notrunc 2>/dev/null"
            RESULT_VARIABLE ret)
        if(NOT ret EQUAL 0)
            message(FATAL_ERROR "patching ${file} at ${offset} failed (${ret})")
        endif()
    endfunction()

    function(make_wave64 in out magic)
        file(READ ${in} hex HEX)
        string(LENGTH "${hex}" hex_length)
        math(EXPR size "${hex_length} / 2")
        string(FIND "${hex}" "4a554e4b1c000000" junk)
        string(FIND "${hex}" "666d7420" fmt)
        if(junk LESS 0 OR fmt LESS 0)
            message(FATAL_ERROR "${in}: no JUNK or fmt chunk")
        endif()
        string(SUBSTRING "${hex}" ${fmt} -1 after_fmt)
        string(FIND "${after_fmt}" "64617461" data)
        if(data LESS 0)
            message(FATAL_ERROR "${in}: no data chunk")
        endif()
        math(EXPR junk "${junk} / 2")
        math(EXPR data "(${fmt} + ${data}) / 2")
        math(EXPR block_align_at "${fmt} + 40")
        string(SUBSTRING "${hex}" ${block_align_at} 2 lo)
        math(EXPR block_align_at "${block_align_at} + 2")
        string(SUBSTRING "${hex}" ${block_align_at} 2 hi)
        math(EXPR block_align "0x${hi}${lo}")
        math(EXPR data_size "${size} - ${data} - 8")
        math(EXPR riff_size "${size} - 8")
        math(EXPR samples "${data_size} / ${block_align}")
        configure_file(${in} ${out} COPYONLY)
        le_escape(${riff_size} 8 riff_escaped)
        le_escape(${data_size} 8 data_escaped)
        le_escape(${samples} 8 samples_escaped)
        patch_bytes(${out} 0 "${magic}\\377\\377\\377\\377")
        patch_bytes(${out} ${junk} "ds64")
        math(EXPR at "${junk} + 8")
        patch_bytes(${out} ${at} "${riff_escaped}${data_escaped}${samples_escaped}")
        math(EXPR at "${data} + 4")
        patch_bytes(${out} ${at} "\\377\\377\\377\\377")
    endfunction()

    foreach(magic RF64 BW64)
        make_wave64(${prefix}_2.wav ${prefix}_2_${magic}.wav ${magic})
        file(REMOVE ${prefix}_hd2_${magic}.mxf)
        run_command(sh ${script} hd -r ${RAW2BMX} -o ${prefix}_hd2_${magic}.mxf -v ${prefix}_video -a ${prefix}_2_${magic}.wav
            -f 25 -R)
        expect_tracks(${prefix}_hd2_${magic}.mxf 2)
        expect_read_ok(${prefix}_hd2_${magic}.mxf)
        # The tracks of the 64-bit input last as long as those of the RIFF input.
        execute_process(COMMAND ${MXF2RAW} --info ${prefix}_hd2_${magic}.mxf OUTPUT_VARIABLE info64)
        execute_process(COMMAND ${MXF2RAW} --info ${prefix}_hd2.mxf OUTPUT_VARIABLE info32)
        string(REGEX MATCHALL "duration *: [0-9]+" durations64 "${info64}")
        string(REGEX MATCHALL "duration *: [0-9]+" durations32 "${info32}")
        if(NOT durations64 STREQUAL durations32)
            message(FATAL_ERROR "${magic} input: durations ${durations64}, RIFF input ${durations32}")
        endif()
    endforeach()

elseif(AES3_TEST STREQUAL "op1a_container_labels")
    # The operational pattern label of an OP-1A file (SMPTE ST 378): byte 15 is 01 for a file with one track (uni-track)
    # and 09 for more (multi-track), byte 16 is 00, and the label appears in the partition packs and the preface. An
    # ST 379-2 constrained file (--st379-2) carries one Container Constraints Sub-Descriptor (SMPTE ST 379-2); a
    # file without the option carries none.
    set(op1a_uni "060e2b34040101[0-9a-f][0-9a-f]0d01020101010100")
    set(op1a_multi "060e2b34040101[0-9a-f][0-9a-f]0d01020101010900")
    set(constraints_key "060e2b34025301010d01010101016700")

    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_1.mxf -q 24 --pcm ${prefix}_audio)
    expect_count(${prefix}_1.mxf "${op1a_uni}" 5 "OP-1A uni-track labels of a one-track file")
    expect_count(${prefix}_1.mxf "${op1a_multi}" 0 "OP-1A multi-track labels of a one-track file")

    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_2.mxf -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)
    expect_count(${prefix}_2.mxf "${op1a_multi}" 5 "OP-1A multi-track labels of a two-track file")
    expect_count(${prefix}_2.mxf "${op1a_uni}" 0 "OP-1A uni-track labels of a two-track file")
    expect_count(${prefix}_2.mxf "${constraints_key}" 0 "Container Constraints Sub-Descriptors without --st379-2")

    run_command(${RAW2BMX} --regtest -t op1a --st379-2 -f 25 -o ${prefix}_3.mxf -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)
    expect_count(${prefix}_3.mxf "${constraints_key}" 1 "Container Constraints Sub-Descriptors with --st379-2")

    # The ARD ZDF XDF flavour signals ST 379-2 itself (and uses 512-byte KAG): one constraints sub-descriptor without
    # --st379-2 too. The picture is an intra stream here; the XAVC Long GOP essence is not in the test set.
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 12 ${prefix}_intra)
    run_command(${RAW2BMX} --regtest -t op1a --ard-zdf-xdf -f 50 -o ${prefix}_xdf.mxf --avc_high_422_intra ${prefix}_intra)
    expect_count(${prefix}_xdf.mxf "${constraints_key}" 1 "Container Constraints Sub-Descriptors with --ard-zdf-xdf")

    # A sound item holds at most 127 essence elements (SMPTE ST 379-1 5.1.3): 127 sound tracks are written, a 128th is
    # refused (the track counter is eight bits and used to wrap).
    set(sound127)
    foreach(i RANGE 1 127)
        list(APPEND sound127 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_127.mxf ${sound127})
    expect_refused("raw2bmx with 128 sound tracks" "At most 127 tracks of one kind"
        ${RAW2BMX} --regtest -t op1a -f 25 -o ${prefix}_128.mxf ${sound127} -q 24 --pcm ${prefix}_audio)

elseif(AES3_TEST STREQUAL "rdd9_container_labels")
    # RDD 9 files carry the multi-track operational pattern label (ST 378) with two or more sound tracks, and no
    # uni-track label. RDD 9 writes 2, 4, 8 or 16 sound tracks here; 127 are accepted and a 128th is refused (ST 379-1
    # 5.1.3), with the same limit as OP-1A (RDD9File.cpp). One sound track is refused (RDD9ContentPackage.cpp).
    set(op1a_uni "060e2b34040101[0-9a-f][0-9a-f]0d01020101010100")
    set(op1a_multi "060e2b34040101[0-9a-f][0-9a-f]0d01020101010900")
    run_command(${CREATE_TEST_ESSENCE} -t 63 -d 24 ${prefix}_video)
    run_command(${CREATE_TEST_ESSENCE} -t 42 -d 24 ${prefix}_audio)
    run_command(${RAW2BMX} --regtest -t rdd9 -f 25 -o ${prefix}_2.mxf
        --mpeg2lg_422p_hl_1080i ${prefix}_video -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)
    expect_count(${prefix}_2.mxf "${op1a_multi}" 4 "RDD 9 multi-track labels of a two-track file")
    expect_count(${prefix}_2.mxf "${op1a_uni}" 0 "RDD 9 uni-track labels of a two-track file")

    set(sound127)
    foreach(i RANGE 1 127)
        list(APPEND sound127 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t rdd9 -f 25 -o ${prefix}_127.mxf --mpeg2lg_422p_hl_1080i ${prefix}_video ${sound127})
    expect_refused("raw2bmx RDD 9 with 128 sound tracks" "At most 127 tracks of one kind"
        ${RAW2BMX} --regtest -t rdd9 -f 25 -o ${prefix}_128.mxf --mpeg2lg_422p_hl_1080i ${prefix}_video ${sound127}
            -q 24 --pcm ${prefix}_audio)

elseif(AES3_TEST STREQUAL "op1a_timecode_track")
    # An OP-1A file written with -y carries the start timecode in its timecode components (the material package and
    # the file source package, two components of the same key) and in the file, as 10:00:00:00 at 25 fps = 900000
    # frames (0xdbba0).
    set(timecode_key "060e2b34025301010d01010101011400")
    set(start_tc_10h "00000000000dbba0")
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 12 ${prefix}_intra)
    run_command(${RAW2BMX} --regtest -t op1a -f 25 -y 10:00:00:00 -o ${prefix}.mxf
        --avc_high_422_intra ${prefix}_intra -q 24 --pcm ${prefix}_audio)
    expect_count(${prefix}.mxf "${timecode_key}" 2 "timecode components of a clip with a start timecode")
    expect_count(${prefix}.mxf "${start_tc_10h}" 2 "start timecode 10:00:00:00 at 25 fps")

elseif(AES3_TEST STREQUAL "xavc_hd_file")
    # The xavc-hd profile writes a file (TV 2 Denmark): 10 PCM tracks, the picture of the 559104-byte CBG size of RDD 32
    # Table C.2 at 25 fps, so with the Class 100 label of RDD 32 Table 2. The picture is AVC-Intra 100, whose slices are of that size, with 9728 bytes of headers.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    file(REMOVE ${prefix}.mxf ${prefix}_10.wav)
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 24 ${prefix}_intra100)
    set(pcm10)
    foreach(i RANGE 1 10)
        list(APPEND pcm10 -q 24 --pcm ${prefix}_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}_10.wav ${pcm10})
    run_command(sh ${script} xavc-hd -r ${RAW2BMX} -o ${prefix}.mxf -v ${prefix}_intra100 -a ${prefix}_10.wav -f 25)

    execute_process(COMMAND ${MXF2RAW} -i ${prefix}.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    string(REGEX MATCHALL "essence_type *: WAVE_PCM" sounds "${info}")
    list(LENGTH sounds sound_count)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "essence_type *: AVCI_100_1080i" OR NOT sound_count EQUAL 10)
        message(FATAL_ERROR "xavc-hd file (${ret}, ${sound_count} sound tracks, 10 expected): ${info}")
    endif()

    # One picture element per frame (24), each of 9728 + 559104 bytes (BER 83 08ae00).
    expect_count(${prefix}.mxf "060e2b34010201010d010301150105008308ae00" 24 "picture elements of the 559104-byte CBG size")

    # The package timecode: two timecode components (material and file source package) and 00:00:00:00 as the material start.
    expect_count(${prefix}.mxf "060e2b34025301010d01010101011400" 2 "timecode components of the xavc-hd file")
    if(NOT info MATCHES "material *: 00:00:00:00\n")
        message(FATAL_ERROR "xavc-hd file: material start timecode is not 00:00:00:00: ${info}")
    endif()

elseif(AES3_TEST STREQUAL "xavc_hd_file_50")
    # xavc-hd at 50 fps (TV 2 Denmark): the 559104-byte CBG of RDD 32 Table C.2 (1920x1080 Class 100 at 25 and 50 fps)
    # for 48 frames of AVC-Intra 50 1080p at 50 Hz, with the 10 PCM tracks of the delivery.
    set(script "${TEST_SOURCE_DIR}/../../meta/dolby_e_delivery/dolby_e_delivery.sh")
    file(REMOVE ${prefix}_50.mxf ${prefix}_50_10.wav)
    run_command(${CREATE_TEST_ESSENCE} -t 10 -d 48 ${prefix}_50_intra50)
    run_command(${CREATE_TEST_ESSENCE} -t 42 -d 48 ${prefix}_50_audio)
    set(pcm10)
    foreach(i RANGE 1 10)
        list(APPEND pcm10 -q 24 --pcm ${prefix}_50_audio)
    endforeach()
    run_command(${RAW2BMX} --regtest -t wave -f 50 -o ${prefix}_50_10.wav ${pcm10})
    run_command(sh ${script} xavc-hd -r ${RAW2BMX} -o ${prefix}_50.mxf -v ${prefix}_50_intra50 -a ${prefix}_50_10.wav -f 50)

    execute_process(COMMAND ${MXF2RAW} -i ${prefix}_50.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
    string(REGEX MATCHALL "essence_type *: WAVE_PCM" sounds "${info}")
    list(LENGTH sounds sound_count)
    if(NOT ret EQUAL 0 OR NOT info MATCHES "essence_type *: AVCI_100_1080p" OR NOT sound_count EQUAL 10)
        message(FATAL_ERROR "xavc-hd file at 50 fps (${ret}, ${sound_count} sound tracks, 10 expected): ${info}")
    endif()

    # One picture element per frame (48), each of 9728 + 559104 bytes (BER 83 08ae00), and the two timecode components.
    expect_count(${prefix}_50.mxf "060e2b34010201010d010301150105008308ae00" 48 "picture elements of the 559104-byte CBG size at 50 fps")
    expect_count(${prefix}_50.mxf "060e2b34025301010d01010101011400" 2 "timecode components of the xavc-hd file at 50 fps")
    file(REMOVE ${prefix}_50.mxf ${prefix}_50_10.wav ${prefix}_50_intra50 ${prefix}_50_audio)

elseif(AES3_TEST STREQUAL "xavc_cbg_sizes")
    # The coded frame sizes of RDD 32 Table C.2 (1920x1080 class 100 and 200) and Table C.3 (4K class 300 and 480) are
    # accepted by --xavc-intra-cbg; the picture element of each frame has 9728 bytes of headers more. A frame with more
    # slice data than the size is refused. The frame-rate columns are not read, so the size stays the caller's choice (matrix row 22).
    run_command(${CREATE_TEST_ESSENCE} -t 10 -d 4 ${prefix}_video)
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 2 ${prefix}_big)
    foreach(size 462848 559104 943104 1134592 1250304 1999872)
        math(EXPR element_size "${size} + 9728")
        hex_value(${element_size} 6 size_hex)
        run_command(${RAW2BMX} --regtest -t op1a --xavc-intra-cbg ${size} -f 25 -o ${prefix}_${size}.mxf --avc_high_422_intra ${prefix}_video)
        expect_count(${prefix}_${size}.mxf "060e2b34010201010d0103011501050083${size_hex}" 4 "picture elements of CBG ${size}")
    endforeach()
    expect_refused("frame over the CBG size" "exceeds the CBG coded frame size" ${RAW2BMX} --regtest -t op1a --xavc-intra-cbg 462848 -f 25 -o ${prefix}_refused.mxf --avc_high_422_intra ${prefix}_big)
    file(REMOVE ${prefix}_video ${prefix}_big)

elseif(AES3_TEST STREQUAL "op1a_continuity_wrap")
    # The system item continuity count is the frame position modulo 65536 (16-bit counter): 0000 at frame 0 and again
    # at frame 65536, FFFF at frame 65535. The 65537 frames of MPEG-2 MP@ML 576i (type 59) are about 1.1 GB.
    file(REMOVE ${prefix}.mxf ${prefix}_video)
    run_command(${CREATE_TEST_ESSENCE} -t 59 -d 65537 ${prefix}_video)
    run_command(${RAW2BMX} --regtest -t op1a --system-item -f 25 -o ${prefix}.mxf --mpeg2lg_mp_ml_576i ${prefix}_video)
    # Bitmap 0x58, rate 0x04, type 00, channel handle 0000, then the 2-byte continuity count.
    set(sys_pack "060e2b34020501010d01030104010100830000395804000000")
    expect_count(${prefix}.mxf "${sys_pack}" 65537 "system metadata packs")
    expect_count(${prefix}.mxf "${sys_pack}0017" 1 "continuity count 0017 at frame 23")
    expect_count(${prefix}.mxf "${sys_pack}ffff" 1 "continuity count FFFF at frame 65535")
    expect_count(${prefix}.mxf "${sys_pack}0000" 2 "continuity count 0000 at frames 0 and 65536")
    file(REMOVE ${prefix}.mxf ${prefix}_video)

elseif(AES3_TEST STREQUAL "raw2bmx_opatom_timecode")
    # The timecode tracks of an OP-Atom file run at the timecode frame rate, not at the sound sample rate the clip
    # wrapped sound track has: the track edit rate is the frame rate, the timecode component's duration is the sound
    # duration in frames (rounded up), and the start timecode and the rounded timecode base are those of -y and -f.
    file(SIZE ${prefix}_audio audio_size)
    math(EXPR samples "${audio_size} / 3")
    hex_value(${samples} 8 samples_hex)
    run_command(${RAW2BMX} --regtest -t wave -f 25 -o ${prefix}.wav -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)

    # 25 Hz: two timecode tracks (material and file source package) and two sound tracks.
    run_command(${RAW2BMX} --regtest -t op1a --opatom -f 25 -o ${prefix}_25.mxf --wave ${prefix}.wav)
    math(EXPR frames "(${samples} * 25 + 47999) / 48000")
    hex_value(${frames} 8 frames_hex)
    expect_count(${prefix}_25.mxf "4b01000800000019" 2 "timecode tracks at 25 Hz")
    expect_count(${prefix}_25.mxf "4b010008" 4 "tracks with an edit rate")
    expect_count(${prefix}_25.mxf "4b0100080000bb8000000001" 2 "sound tracks at 48000 Hz")
    expect_count(${prefix}_25.mxf "0202000800000000${frames_hex}" 4 "timecode durations in frames")
    expect_count(${prefix}_25.mxf "0202000800000000${samples_hex}" 4 "sound durations in samples")
    expect_count(${prefix}_25.mxf "150200020019" 2 "rounded timecode base 25")

    # 29.97 Hz with a start timecode: the rate is 30000/1001, the base 30 and the start 01:00:00:00 (108000 frames).
    run_command(${RAW2BMX} --regtest -t op1a --opatom -f 30000/1001 -y 01:00:00:00 -o ${prefix}_2997.mxf
        --wave ${prefix}.wav)
    math(EXPR frames "(${samples} * 30000 + 1001 * 48000 - 1) / (1001 * 48000)")
    hex_value(${frames} 8 frames_hex)
    expect_count(${prefix}_2997.mxf "4b01000800007530000003e9" 2 "timecode tracks at 30000/1001 Hz")
    expect_count(${prefix}_2997.mxf "0202000800000000${frames_hex}" 4 "timecode durations in frames")
    expect_count(${prefix}_2997.mxf "15020002001e" 2 "rounded timecode base 30")
    expect_count(${prefix}_2997.mxf "15010008000000000001a5e0" 2 "start timecode 01:00:00:00")

    # --dur counts sound samples in a clip-wrapped sound-only file, and the read of several samples stops at it: it
    # used to write a whole read (1920 samples) for --dur 100.
    run_command(${RAW2BMX} --regtest -t op1a --opatom -f 25 --dur 100 -o ${prefix}_dur.mxf --wave ${prefix}.wav)
    hex_value(100 8 dur_hex)
    expect_count(${prefix}_dur.mxf "0202000800000000${dur_hex}" 4 "sound durations of --dur 100, in samples")

    # --no-tc-track writes no timecode track.
    run_command(${RAW2BMX} --regtest -t op1a --opatom --no-tc-track -f 25 -o ${prefix}_none.mxf --wave ${prefix}.wav)
    expect_count(${prefix}_none.mxf "060e2b34025301010d01010101011400" 0 "timecode components")
    expect_count(${prefix}_none.mxf "4b010008" 2 "tracks with an edit rate")

elseif(AES3_TEST STREQUAL "raw2bmx_shortest_input")
    # The file runs for the shortest input, or for --dur: a longer input is cut at the end of the shorter one, sample
    # for sample (1920 samples of 3 bytes per 25 Hz frame).
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 24 ${prefix}_video)
    run_command(${CREATE_TEST_ESSENCE} -t 42 -d 48 ${prefix}_long_audio)
    run_command(${CREATE_TEST_ESSENCE} -t 42 -d 12 ${prefix}_short_audio)
    foreach(case "long;none;24" "short;none;12" "long;--dur;10")
        list(GET case 0 audio)
        list(GET case 1 dur_option)
        list(GET case 2 frames)
        set(dur_args)
        if(NOT dur_option STREQUAL "none")
            set(dur_args ${dur_option} ${frames})
        endif()
        set(name ${prefix}_${audio}_${frames})
        run_command(${RAW2BMX} --regtest -t op1a -f 25 ${dur_args} -o ${name}.mxf
            --avci100_1080p ${prefix}_video -q 24 --pcm ${prefix}_${audio}_audio)
        execute_process(COMMAND ${MXF2RAW} -i ${name}.mxf OUTPUT_VARIABLE info RESULT_VARIABLE ret)
        string(REGEX MATCHALL "count='[0-9]+'" counts "${info}")
        list(REMOVE_DUPLICATES counts)
        if(NOT ret EQUAL 0 OR NOT counts STREQUAL "count='${frames}'")
            message(FATAL_ERROR "${audio} audio ${dur_args}: durations ${counts}, ${frames} frames expected (${ret})")
        endif()
        run_command(${MXF2RAW} --ess-out ${name} ${name}.mxf)
        file(READ ${name}_a0.raw out_bytes HEX)
        file(READ ${prefix}_${audio}_audio in_bytes HEX)
        string(LENGTH "${out_bytes}" out_length)
        math(EXPR expected_length "${frames} * 1920 * 3 * 2")
        string(SUBSTRING "${in_bytes}" 0 ${expected_length} in_prefix)
        if(NOT out_length EQUAL expected_length OR NOT out_bytes STREQUAL in_prefix)
            message(FATAL_ERROR "${audio} audio ${dur_args}: the sound is not the first ${frames} frames of the input")
        endif()
    endforeach()

else()
    message(FATAL_ERROR "unknown test ${AES3_TEST}")
endif()
