# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# raw2bmx --embed-xml with XML that is written in a generic stream partition: unknown, byte oriented
# and little endian byte orders, for each clip type that supports embedded XML

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

# 32-bit encoding with an unusual octet order: the byte order is unknown
create_fixture(xml_utf32_unknown embed_xml_unknown.xml)
# 32-bit little endian encoding
create_fixture(xml_utf32_le embed_xml_le.xml)
# UTF-8 that is too large for a text based set: 8192 elements. The text has no 0x0a bytes, so that
# file(WRITE) writes the same bytes on every platform.
set(elements "<b>text</b>")
foreach(i RANGE 1 13)
    string(APPEND elements "${elements}")
endforeach()
file(WRITE embed_xml_bytes.xml "<?xml version=\"1.0\" encoding=\"UTF-8\"?><a>${elements}</a>")

create_essence(42 3 embed_xml_audio)
create_essence(7 3 embed_xml_avci)
create_essence(11 3 embed_xml_d10)
create_essence(14 3 embed_xml_mpeg2lg)

set(xml_opts --embed-xml embed_xml_unknown.xml --embed-xml embed_xml_le.xml --embed-xml embed_xml_bytes.xml)

run_cli(ok "op1a" ${RAW2BMX} -t op1a -f 25 -o embed_xml_op1a.mxf ${xml_opts}
        --avci100_1080i embed_xml_avci -q 24 --pcm embed_xml_audio)
run_cli(ok "d10" ${RAW2BMX} -t d10 -f 25 -o embed_xml_d10.mxf ${xml_opts}
        --d10_50 embed_xml_d10 -q 24 --pcm embed_xml_audio)
run_cli(ok "rdd9" ${RAW2BMX} -t rdd9 -f 25 -o embed_xml_rdd9.mxf ${xml_opts}
        --mpeg2lg_422p_hl_1080i embed_xml_mpeg2lg
        -q 24 --locked true --pcm embed_xml_audio -q 24 --locked true --pcm embed_xml_audio)

# the embedded XML is read back and is identical to the input files
# read_embedded_xml(<clip type>)
function(read_embedded_xml clip_type)
    file(GLOB old_outputs "embed_xml_text_${clip_type}_*")
    if(old_outputs)
        file(REMOVE ${old_outputs})
    endif()
    run_cli(ok "${clip_type} read" ${MXF2RAW} --info --text-out embed_xml_text_${clip_type} embed_xml_${clip_type}.mxf)
    file(GLOB outputs "embed_xml_text_${clip_type}_*")
    list(LENGTH outputs num_outputs)
    if(NOT num_outputs EQUAL 3)
        message(FATAL_ERROR "${clip_type}: ${num_outputs} text objects read back, expected 3: '${outputs}'")
    endif()
    foreach(input embed_xml_unknown.xml embed_xml_le.xml embed_xml_bytes.xml)
        set(found FALSE)
        foreach(output ${outputs})
            execute_process(COMMAND ${CMAKE_COMMAND} -E compare_files ${input} ${output}
                RESULT_VARIABLE ret
            )
            if(ret EQUAL 0)
                set(found TRUE)
            endif()
        endforeach()
        if(NOT found)
            message(FATAL_ERROR "${clip_type}: no text object read back is identical to ${input}: '${outputs}'")
        endif()
    endforeach()
endfunction()

read_embedded_xml(op1a)
read_embedded_xml(d10)
read_embedded_xml(rdd9)
