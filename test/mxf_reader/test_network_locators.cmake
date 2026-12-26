# Test reading an MXF AS02 file containing 2 PCM tracks, where each file descriptor has more than one network locator

include("${TEST_SOURCE_DIR}/../testing.cmake")


if(TEST_MODE STREQUAL "samples")
    file(MAKE_DIRECTORY ${BMX_TEST_SAMPLES_DIR})

    set(output_dir ${BMX_TEST_SAMPLES_DIR}/test_network_locators)
    set(output_info_file ${BMX_TEST_SAMPLES_DIR}/info_network_locators.xml)
else()
    set(output_dir test_network_locators)
    set(output_info_file info_network_locators.xml)
endif()

set(output_version_file ${output_dir}/test_network_locators.mxf)

set(create_test_audio ${CREATE_TEST_ESSENCE}
    -t 1
    -d 3
    audio_network_locators
)

set(create_command ${RAW2BMX}
    --regtest
    -t as02
    -f 25
    -y 10:11:12:13
    --clip test
    -o ${output_dir}
    -q 16 --locked true --pcm audio_network_locators
    -q 16 --locked true --pcm audio_network_locators
)

set(add_locators_command ${ADD_NETWORK_LOCATORS}
    ${output_version_file}
)

set(read_command ${MXF2RAW}
    --regtest
    --info
    --info-format xml
    --info-file ${output_info_file}
    --track-chksum md5
    ${output_version_file}
)

run_test_b(
    "${TEST_MODE}"
    "${BMX_TEST_WITH_VALGRIND}"
    ""
    "${create_test_audio}"
    ""
    "${create_command}"
    "${add_locators_command}"
    ""
    "${read_command}"
    "${output_info_file}"
    "network_locators.md5"
)
