# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# AS-11 descriptive metadata framework file values: date-time and date forms, durations, positions
# and strings with invalid UTF-8 data

if(NOT TEST_MODE STREQUAL "check")
    return()
endif()

include("${TEST_SOURCE_DIR}/cli_common.cmake")

create_essence(42 3 as11_dm_audio)
create_essence(7 3 as11_dm_avci)

set(core_file "${TEST_SOURCE_DIR}/../as11/as11_core_framework.txt")
file(READ "${TEST_SOURCE_DIR}/../as11/ukdpp_framework.txt" ukdpp_base)
string(REGEX REPLACE "CompletionDate: [^\n]*\n" "" ukdpp_base "${ukdpp_base}")
string(REGEX REPLACE "LineUpStart: [^\n]*\n" "" ukdpp_base "${ukdpp_base}")

# run_dpp(<expected> <description> <extra UKDPP lines>)
#   LineUpStart and CompletionDate are required: the default values are added if the lines don't set them
function(run_dpp expected description lines)
    set(defaults)
    if(NOT lines MATCHES "LineUpStart")
        string(APPEND defaults "LineUpStart: 09:58:00:00\n")
    endif()
    if(NOT lines MATCHES "CompletionDate")
        string(APPEND defaults "CompletionDate: 2011-08-01\n")
    endif()
    file(WRITE as11_dm_ukdpp.txt "${ukdpp_base}${defaults}${lines}")
    run_cli(${expected} "${description}" ${RAW2BMX} -t as11op1a -f 25 -y 09:58:00:00 -o as11_dm_out.mxf
            --dm-file as11 "${core_file}" --dm-file dpp as11_dm_ukdpp.txt
            --avci100_1080i as11_dm_avci -q 24 --pcm as11_dm_audio)
endfunction()

run_dpp(ok "CompletionDate date" "CompletionDate: 2011-08-01\n")
run_dpp(ok "CompletionDate date and time" "CompletionDate: 2011-08-01T10:20:30\n")
run_dpp(fail "CompletionDate date and time month 13" "CompletionDate: 2011-13-01T10:20:30\n")
run_dpp(fail "CompletionDate date and time hour 24" "CompletionDate: 2011-08-01T24:20:30\n")
run_dpp(fail "CompletionDate date month 13" "CompletionDate: 2011-13-01\n")

run_dpp(ok "TotalProgrammeDuration frames" "TotalProgrammeDuration: 3\n")
run_dpp(ok "TotalProgrammeDuration timecode" "TotalProgrammeDuration: 00:00:00:03\n")
run_dpp(fail "TotalProgrammeDuration negative timecode" "TotalProgrammeDuration: 00:00:-1:03\n")
run_dpp(fail "TotalProgrammeDuration invalid" "TotalProgrammeDuration: x\n")

run_dpp(ok "LineUpStart timecode" "LineUpStart: 09:58:00:00\n")
run_dpp(fail "LineUpStart seconds out of range" "LineUpStart: 09:58:32768:00\n")
run_dpp(fail "LineUpStart invalid" "LineUpStart: x\n")

# a string with invalid UTF-8 data is truncated before the invalid byte; a string that starts with
# it is not written. The value written is read back with mxf2raw.
string(REGEX REPLACE "Distributor: [^\n]*\n" "" ukdpp_base "${ukdpp_base}")
string(ASCII 255 invalid_byte)
run_dpp(ok "Distributor invalid UTF-8" "Distributor: AB${invalid_byte}CD\n")
expect_info_item(as11_dm_out.mxf distributor "AB" --as11)
run_dpp(ok "Distributor invalid UTF-8 only" "Distributor: ${invalid_byte}\n")
expect_no_info_item(as11_dm_out.mxf distributor --as11)
