# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# Needs Clang, and the libraries built with -fsanitize=fuzzer-no-link (see .github/workflows/fuzz.yml)
if(NOT CMAKE_CXX_COMPILER_ID MATCHES "Clang")
    message(FATAL_ERROR "BMX_BUILD_FUZZERS needs Clang")
endif()

add_executable(fuzz_mxf_reader
    fuzz_mxf_reader.cpp
)
target_link_libraries(fuzz_mxf_reader bmx -fsanitize=fuzzer)

add_executable(fuzz_essence_parsers
    fuzz_essence_parsers.cpp
)
target_link_libraries(fuzz_essence_parsers bmx -fsanitize=fuzzer)

include("${PROJECT_SOURCE_DIR}/cmake/source_filename.cmake")

# The applications as fuzz targets: add_fuzz_app(<application> <library> <source>...)
function(add_fuzz_app app library)
    set(sources)
    foreach(source ${ARGN})
        list(APPEND sources "${PROJECT_SOURCE_DIR}/apps/${app}/${source}")
    endforeach()
    # main() of the application is app_main() here; the application can include its own headers
    set_property(SOURCE "${PROJECT_SOURCE_DIR}/apps/${app}/${app}.cpp" APPEND PROPERTY
        COMPILE_DEFINITIONS main=app_main
    )
    string(TOUPPER ${app} app_upper)
    add_executable(fuzz_${app}
        fuzz_app.cpp
        ${sources}
    )
    target_include_directories(fuzz_${app} PRIVATE "${PROJECT_BINARY_DIR}")
    target_compile_definitions(fuzz_${app} PRIVATE HAVE_CONFIG_H FUZZ_${app_upper})
    target_link_libraries(fuzz_${app} ${library} -fsanitize=fuzzer)
    set_source_filename(fuzz_${app} "${PROJECT_SOURCE_DIR}" "bmx")
endfunction()

add_fuzz_app(mxf2raw bmx
    APPInfoOutput.cpp AS10InfoOutput.cpp AS11InfoOutput.cpp AvidInfoOutput.cpp mxf2raw.cpp OutputFileManager.cpp)
add_fuzz_app(bmxtranswrap bmx_app_writers bmxtranswrap.cpp MXFInputTrack.cpp)
add_fuzz_app(raw2bmx bmx_app_writers raw2bmx.cpp RawInputTrack.cpp)

add_custom_target(fuzz_targets DEPENDS
    fuzz_mxf_reader fuzz_essence_parsers fuzz_mxf2raw fuzz_bmxtranswrap fuzz_raw2bmx
)
