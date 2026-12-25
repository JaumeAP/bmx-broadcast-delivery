# Option to only build the library
option(BMX_BUILD_LIB_ONLY "Build bmx, MXF and MXF++ libraries only" OFF)

# Option to build testing
# This option is ignored if BUILD_TESTING is defined and falsy
option(BMX_BUILD_TESTING "Build testing" ON)

# Option to build all the apps
option(BMX_BUILD_APPS "Build all the apps" ON)

# Option to build all the tools
option(BMX_BUILD_TOOLS "Build all the tools" ON)

# Option to compile bmx's own sources (not the vendored deps) with the strict
# warning set (-Wshadow -Wconversion -Wsign-conversion); ignored with MSVC
option(BMX_STRICT_WARNINGS "Compile bmx's own sources with the strict warning set" ON)

# Option to treat warnings in bmx's own sources as errors; off by default so a
# newer compiler that adds warnings does not break the build
option(BMX_WARNINGS_AS_ERRORS "Treat warnings in bmx's own sources as errors" OFF)

# Option to build bmxloudness, the EBU R 128 loudness meter of the optional EBU layer
# (docs/standards_layers.md); off by default
option(BMX_BUILD_EBU_R128 "Build the bmxloudness EBU R 128 loudness meter" OFF)

# Option to build the libFuzzer targets in test/fuzz; needs Clang
option(BMX_BUILD_FUZZERS "Build the fuzz targets" OFF)

# Option to download what the build needs and the system does not have: the expat and uriparser
# sources, and the test/frame337 submodule. Set it to OFF for builds without network access
option(BMX_DOWNLOAD_MISSING "Download missing dependencies and test data" ON)

# Option to change the directory where test sample files are written
set(BMX_TEST_SAMPLES_DIR "test_samples" CACHE STRING "Directory for writing test sample files")

# Option to enable testing of large files
option(BMX_TEST_LARGE_FILE "Test large (>4GB) files" OFF)

if(UNIX)
    # Option to build a shared object library
    option(BUILD_SHARED_LIBS "Build using shared libraries" ON)

    # Run tests with valgrind
    option(BMX_TEST_WITH_VALGRIND "Run tests with valgrind" OFF)

    # Option to build libMXF from an installed library found using pkg-config
    option(BMX_BUILD_LIBMXF_LIB "Build libMXF from installed library" OFF)

    # Option to build libMXF++ from an installed library found using pkg-config
    option(BMX_BUILD_LIBMXFPP_LIB "Build libMXF++ from installed library" OFF)

    # Build with libcurl for reading MXF files over HTTP(s)
    option(BMX_BUILD_WITH_LIBCURL "Build with libcurl library" OFF)

    # Option to build expat from source in deps/ or from the git repo
    option(BMX_BUILD_EXPAT_SOURCE "Build expat from source" OFF)

    # Option to build uriparser from source in deps/ or from the git repo
    option(BMX_BUILD_URIPARSER_SOURCE "Build uriparser from source" OFF)
elseif(MSVC)
    # Shared library currently not supported
    set(BUILD_SHARED_LIBS OFF CACHE BOOL "Build using shared libraries")
	
	# Option to build expat from source in deps/ or from the git repo
	option(BMX_BUILD_EXPAT_SOURCE "Build expat from source" ON)

    # Option to set to use the runtime
    set(BMX_SET_MSVC_RUNTIME "MD" CACHE STRING "Set MSVC debug/release runtime to 'MD' (MultiThreadedDLL), 'MT' (MultiThreaded) or 'default' (use the default)")
    set_property(CACHE BMX_SET_MSVC_RUNTIME PROPERTY STRINGS MD MT default)
endif()
