# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# The test groups: each group is a test_<group>.cpp source and a ctest entry bmx_unit_<group>, so that
# 'ctest -R bmx_unit_<group>' runs one group
set(unit_test_groups
    common
    essence_parser
    mxf_helper
    wave_sound
    writer_helper
    apps
)

set(unit_test_sources
    test_unit.cpp
    unit_test.cpp
    unit_test.h
)
foreach(group ${unit_test_groups})
    list(APPEND unit_test_sources test_${group}.cpp)
endforeach()

add_executable(bmx_unit_tests
    ${unit_test_sources}
)

# src is needed for the private st436/RDD6MetadataXML.h header
target_include_directories(bmx_unit_tests PRIVATE
    ${PROJECT_SOURCE_DIR}/src
)

target_link_libraries(bmx_unit_tests PRIVATE
    bmx
)

include("${PROJECT_SOURCE_DIR}/cmake/source_filename.cmake")
set_source_filename(bmx_unit_tests "${CMAKE_CURRENT_LIST_DIR}" "bmx")

# Arguments: the test data directory (the test source directory) and the work directory
foreach(group ${unit_test_groups})
    add_test(NAME bmx_unit_${group}
        COMMAND bmx_unit_tests "${PROJECT_SOURCE_DIR}/test" "${CMAKE_CURRENT_BINARY_DIR}" ${group}
    )
endforeach()
