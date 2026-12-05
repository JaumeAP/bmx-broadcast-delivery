include("${CMAKE_CURRENT_SOURCE_DIR}/../testing.cmake")

setup_test_dir("opatom")

foreach(test pcm aes3_non_audio refusals)
    set(args
        "${common_args}"
        -D OPATOM_TEST=${test}
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_opatom.cmake"
    )
    setup_test("opatom" "bmx_opatom_${test}" "${args}")
endforeach()
