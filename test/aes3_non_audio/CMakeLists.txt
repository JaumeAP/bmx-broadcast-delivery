include("${CMAKE_CURRENT_SOURCE_DIR}/../testing.cmake")

setup_test_dir("aes3_non_audio")

set(tests raw2bmx_op1a raw2bmx_rdd9 bmxtranswrap group_split sound_coding raw2bmx_op1a_rdd32 raw2bmx_op1a_rdd32_50p raw2bmx_op1a_rdd32_60p raw2bmx_op1a_xavc_cbg op1a_container_labels raw2bmx_opatom_timecode raw2bmx_shortest_input rdd9_container_labels op1a_timecode_track op1a_continuity_wrap xavc_cbg_sizes raw2bmx_rdd9_ard_zdf_hdf refusals)
# xavc-hd writes a file only in the delivery shell tests (POSIX), like the other delivery_* tests.
if(UNIX)
    list(APPEND tests xavc_hd_file xavc_hd_file_50)
endif()
# The delivery script is a POSIX shell script.
if(UNIX)
    list(APPEND tests delivery_audio delivery_ed2 delivery_ard delivery_ard_partitions delivery_anc delivery_as11 delivery_as11_x1 delivery_rtve delivery_hd delivery_refusals)
endif()

foreach(test ${tests})
    set(args
        "${common_args}"
        -D AES3_TEST=${test}
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_aes3_non_audio.cmake"
    )
    setup_test("aes3_non_audio" "bmx_aes3_non_audio_${test}" "${args}")
endforeach()

# Over 30 s each: ctest -LE slow leaves them out
set_property(TEST bmx_aes3_non_audio_op1a_continuity_wrap APPEND PROPERTY LABELS slow)
if(UNIX)
    set_property(TEST bmx_aes3_non_audio_delivery_ard_partitions APPEND PROPERTY LABELS slow)
endif()
