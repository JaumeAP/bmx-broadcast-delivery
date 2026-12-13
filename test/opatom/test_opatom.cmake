# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# Tests raw2bmx --opatom: an SMPTE ST 390 OP-Atom file holding one clip-wrapped sound track.
#
# The file is checked byte for byte against the ST 390 constraints and its recommended partitioning for constant
# bit rate index tables (ST 390 6, 8.2.4, 9.1):
#   * the OP-Atom label 060e2b34.04010102.0d010201.10000000 (one essence track with one source clip, Tables 2 and 3)
#     in the preface and in the header, body and footer partition packs;
#   * a closed and complete header partition with the header metadata and the index table (IndexSID 1, BodySID 0);
#   * one closed body partition (IndexSID 0, BodySID 2) holding the whole essence container as one clip;
#   * a closed and complete footer partition (IndexSID 1) repeating the index table, without header metadata;
#   * the preface's primary package set;
#   * the other conditions MediaInfo 26.10 reports for OP-Atom: no run-in, header metadata only in the header
#     partition, one material package, one file package, no multiple descriptor and one essence container.
# The essence read back by mxf2raw equals the input samples.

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

# Checks the partitions, labels and essence of an OP-Atom file whose clip has the element type `element`
# (02 BWF, 04 AES3) and holds the samples of `input`.
function(check_opatom file element input)
    set(op_atom "060e2b34040101020d01020110000000")
    set(pp "060e2b34020501010d010201010")
    # Partition pack fields from Index Byte Count to the OP label: Index Byte Count (8 bytes), IndexSID, Body Offset
    # (8 bytes), BodySID, Operational Pattern
    set(any8 "[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]")
    expect_count(${file} "${op_atom}" 4 "OP-Atom labels (preface and three partition packs)")
    expect_count(${file} "${pp}2040[0-9a-f]+${any8}00000001${any8}00000000${op_atom}" 1
        "closed complete header partition with the index table")
    expect_count(${file} "${pp}3040[0-9a-f]+000000000000000000000000000000000000000000000002${op_atom}" 1
        "closed complete body partition with the essence container")
    expect_count(${file} "${pp}4040[0-9a-f]+${any8}00000001${any8}00000000${op_atom}" 1
        "closed complete footer partition with the repeated index table")
    expect_count(${file} "060e2b34025301010d01020101100100" 2 "index table segments")
    expect_count(${file} "060e2b34010201010d01030116[0-9a-f][0-9a-f]${element}[0-9a-f][0-9a-f]" 1
        "clip-wrapped sound elements")
    # Primary Package (local tag 3B08) in the preface
    expect_count(${file} "3b080010" 1 "primary package")

    # The conditions MediaInfo 26.10 reports for OP-Atom (File_Mxf.cpp, "OP-Atom (SMPTE ST 390:2011)")
    string(REPEAT "[0-9a-f]" 6 hex3)
    string(REPEAT "[0-9a-f]" 16 hex8)
    set(zero8 "0000000000000000")
    # BER length of the partition pack, Major and Minor Version, KAG Size, then This, Previous and Footer Partition
    set(pack_start "83${hex3}[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]${hex8}${hex8}${hex8}")
    # No run-in: the file starts with the header partition pack key
    expect_count(${file} "^${pp}2040" 1 "run-in")
    # Header metadata and the index table only where ST 390 puts them: a Header Byte Count of 0 in the body and
    # footer partitions, no index in the body partition
    expect_count(${file} "${pp}30400${pack_start}${zero8}${zero8}00000000${hex8}00000002${op_atom}" 1
        "body partition without header metadata or index table")
    expect_count(${file} "${pp}40400${pack_start}${zero8}${hex8}00000001${hex8}00000000${op_atom}" 1
        "footer partition without header metadata, with an index table")
    # One Material Package, one File Package, no Multiple Descriptor
    expect_count(${file} "060e2b34025301010d01010101013600" 1 "material packages")
    expect_count(${file} "060e2b34025301010d01010101013700" 1 "file packages")
    expect_count(${file} "060e2b34025301010d01010101014400" 0 "multiple descriptors")
    # A single entry in the preface's essence containers (local tag 3B0A: count 1, element size 16)
    expect_count(${file} "3b0a001800000001" 1 "essence containers of the preface")

    execute_process(COMMAND ${MXF2RAW} -i ${file}
        OUTPUT_VARIABLE info
        ERROR_VARIABLE info_err
        RESULT_VARIABLE ret
    )
    if(NOT ret EQUAL 0 OR NOT info_err STREQUAL "")
        message(FATAL_ERROR "mxf2raw failed or warned (${ret}): ${info_err}")
    endif()
    if(NOT info MATCHES "op_label *: OPAtom \\(multi_source_clip='false', multi_essence_track='false'" OR
            NOT info MATCHES "frame_wrapped *: false" OR
            NOT info MATCHES "edit_rate *: 48000/1")
        message(FATAL_ERROR "mxf2raw does not describe a clip-wrapped OP-Atom file at 48000/1:\n${info}")
    endif()

    run_command(${MXF2RAW} --ess-out ${file}_ess ${file})
    file(READ ${file}_ess_a0.raw out_bytes HEX)
    file(READ ${input} in_bytes HEX)
    if(NOT out_bytes STREQUAL in_bytes)
        message(FATAL_ERROR "the essence of ${file} differs from ${input}")
    endif()
endfunction()

set(prefix "${OPATOM_TEST}")

run_command(${CREATE_TEST_ESSENCE} -t 42 -d 24 ${prefix}_audio)

if(OPATOM_TEST STREQUAL "pcm")
    run_command(${RAW2BMX} --regtest -t op1a --opatom -f 25 -o ${prefix}.mxf -q 24 --pcm ${prefix}_audio)
    check_opatom(${prefix}.mxf 02 ${prefix}_audio)

elseif(OPATOM_TEST STREQUAL "aes3_non_audio")
    # A data track (e.g. SMPTE ST 337 Dolby E) with its Sound Essence Coding label: the AES3 clip-wrapped mapping
    run_command(${RAW2BMX} --regtest -t op1a --opatom -f 25 -o ${prefix}.mxf
        -q 24 --aes3-non-audio 20 --sound-coding urn:smpte:ul:060e2b34.04010101.04020202.03021c00 --pcm ${prefix}_audio
    )
    check_opatom(${prefix}.mxf 04 ${prefix}_audio)
    expect_count(${prefix}.mxf "3d060010060e2b34040101010402020203021c00" 1 "Sound Essence Coding")

elseif(OPATOM_TEST STREQUAL "refusals")
    set(needs_op1a "The --opatom option requires the op1a clip type")
    set(own_partitions "The --opatom option sets its own partitions")
    # The clip wrapping that --opatom implies takes a single sound track.
    set(single_track "OP-1A clip wrapping only supported for a single sound track")
    expect_refused("an rdd9 clip type" "${needs_op1a}"
        ${RAW2BMX} --regtest -t rdd9 --opatom -f 25 -o ${prefix}_rdd9.mxf -q 24 --pcm ${prefix}_audio)
    expect_refused("an as11op1a clip type" "${needs_op1a}"
        ${RAW2BMX} --regtest -t as11op1a --opatom -f 25 -o ${prefix}_as11.mxf -q 24 --pcm ${prefix}_audio)
    foreach(option --body-part --min-part --index-follows --system-item --ard-zdf-xdf)
        expect_refused("${option}" "${own_partitions}"
            ${RAW2BMX} --regtest -t op1a --opatom ${option} -f 25 -o ${prefix}_option.mxf -q 24 --pcm ${prefix}_audio)
    endforeach()
    expect_refused("--part" "OP-Atom does not support a partition interval"
        ${RAW2BMX} --regtest -t op1a --opatom --part 10 -f 25 -o ${prefix}_part.mxf -q 24 --pcm ${prefix}_audio)
    expect_refused("two sound tracks" "${single_track}"
        ${RAW2BMX} --regtest -t op1a --opatom --track-map mono -f 25 -o ${prefix}_two.mxf
            -q 24 --pcm ${prefix}_audio -q 24 --pcm ${prefix}_audio)
    run_command(${CREATE_TEST_ESSENCE} -t 8 -d 6 ${prefix}_video)
    expect_refused("a picture track" "${single_track}"
        ${RAW2BMX} --regtest -t op1a --opatom -f 25 -o ${prefix}_picture.mxf --avci100_1080i ${prefix}_video)

else()
    message(FATAL_ERROR "unknown test ${OPATOM_TEST}")
endif()
