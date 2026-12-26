include("${CMAKE_CURRENT_SOURCE_DIR}/../testing.cmake")

setup_test_dir("mxf_reader")

add_executable(add_network_locators
    add_network_locators.cpp
)

target_link_libraries(add_network_locators PRIVATE
    bmx
)

include("${PROJECT_SOURCE_DIR}/cmake/source_filename.cmake")
set_source_filename(add_network_locators "${CMAKE_CURRENT_LIST_DIR}" "bmx")

set(tests
    avci
    d10
    dv
    mpeg2lg
    network_locators
    unc
)

foreach(test ${tests})
    set(args
        "${common_args}"
        -D ADD_NETWORK_LOCATORS=$<TARGET_FILE:add_network_locators>
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test_${test}.cmake"
    )
    setup_test("mxf_reader" "bmx_mxf_reader_${test}" "${args}")
endforeach()

add_dependencies(bmx_mxf_reader_network_locators_samples add_network_locators)
add_dependencies(bmx_mxf_reader_network_locators_data add_network_locators)
