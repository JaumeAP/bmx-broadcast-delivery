# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

add_executable(bmxloudness
    bmxloudness.cpp
    ${BMX_WIN_MANIFEST_SRC}
)

install(TARGETS bmxloudness DESTINATION ${CMAKE_INSTALL_BINDIR})
