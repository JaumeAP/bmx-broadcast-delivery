if(uriparser_link_lib)
    return()
endif()


set(build_uriparser_source ${BMX_BUILD_URIPARSER_SOURCE})
if(MSVC)
    set(build_uriparser_source ON)
endif()
if(NOT build_uriparser_source)
    include(FindPkgConfig)

    pkg_search_module(PC_uriparser uriparser liburiparser QUIET IMPORTED_TARGET)
    if(NOT PC_uriparser_FOUND)
        find_library(LIB_uriparser uriparser)
        find_path(uriparser_include_dirs
            NAMES uriparser/Uri.h
        )
        if(NOT LIB_uriparser OR NOT uriparser_include_dirs)
            if(NOT BMX_DOWNLOAD_MISSING AND NOT EXISTS "${PROJECT_SOURCE_DIR}/deps/uriparser")
                message(FATAL_ERROR "uriparser dependency not found")
            endif()
            message("-- uriparser not found: building it from source")
            set(build_uriparser_source ON)
        endif()
    endif()
endif()

if(build_uriparser_source)
    include(FetchContent)

    set(URIPARSER_BUILD_DOCS OFF CACHE INTERNAL "")
    set(URIPARSER_BUILD_TESTS OFF CACHE INTERNAL "")
    set(URIPARSER_BUILD_TOOLS OFF CACHE INTERNAL "")

    if(EXISTS "${PROJECT_SOURCE_DIR}/deps/uriparser")
        FetchContent_Declare(liburiparser
            SOURCE_DIR "${PROJECT_SOURCE_DIR}/deps/uriparser"
        )
        message("-- Build using uriparser in deps/")
    else()
        FetchContent_Declare(liburiparser
            GIT_REPOSITORY https://github.com/uriparser/uriparser
            GIT_TAG uriparser-1.0.3
        )
        message("-- Build using uriparser from git repo")
    endif()

    FetchContent_MakeAvailable(liburiparser)

    set(uriparser_link_lib uriparser)
else()
    if(PC_uriparser_FOUND)
        set(uriparser_link_lib PkgConfig::PC_uriparser)
    else()
        add_library(liburiparser UNKNOWN IMPORTED)
        set_target_properties(liburiparser PROPERTIES
            IMPORTED_LOCATION ${LIB_uriparser}
            INTERFACE_INCLUDE_DIRECTORIES ${uriparser_include_dirs}
        )
        set(uriparser_link_lib liburiparser)
    endif()
endif()
