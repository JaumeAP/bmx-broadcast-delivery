# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

add_executable(bmxloudness
    bmxloudness.cpp
    ${BMX_WIN_MANIFEST_SRC}
)

# Apple's Accelerate framework (vDSP) for the true peak filter, where it is available
if(APPLE)
    find_library(ACCELERATE_FRAMEWORK Accelerate)
    if(ACCELERATE_FRAMEWORK)
        target_compile_definitions(bmxloudness PRIVATE BMX_HAVE_ACCELERATE)
        target_link_libraries(bmxloudness ${ACCELERATE_FRAMEWORK})
    endif()
endif()

install(TARGETS bmxloudness DESTINATION ${CMAKE_INSTALL_BINDIR})
