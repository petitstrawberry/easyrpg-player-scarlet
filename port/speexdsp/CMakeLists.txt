# SPDX-License-Identifier: MIT
# Native scalar resampler only; retain upstream SpeexDSP sources/notices.
cmake_minimum_required(VERSION 3.18)
project(ScarletSpeexResampler C)
set(SPEEX_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/../../deps/speexdsp-1.2.1")
set(INCLUDE_STDINT "#include <stdint.h>")
set(SIZE16 int16_t)
set(USIZE16 uint16_t)
set(SIZE32 int32_t)
set(USIZE32 uint32_t)
configure_file("${SPEEX_SOURCE}/include/speex/speexdsp_config_types.h.in"
    "include/speex/speexdsp_config_types.h" @ONLY)
add_library(speexdsp STATIC "${SPEEX_SOURCE}/libspeexdsp/resample.c")
target_include_directories(speexdsp PRIVATE "${SPEEX_SOURCE}/include" "${CMAKE_CURRENT_BINARY_DIR}/include/speex")
target_compile_definitions(speexdsp PRIVATE FLOATING_POINT=1 EXPORT=)
install(TARGETS speexdsp ARCHIVE DESTINATION lib)
install(FILES "${SPEEX_SOURCE}/include/speex/speex_resampler.h"
    "${SPEEX_SOURCE}/include/speex/speexdsp_types.h" "${CMAKE_CURRENT_BINARY_DIR}/include/speex/speexdsp_config_types.h"
    DESTINATION include/speex)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/speexdspConfig.cmake"
    "add_library(speexdsp::speexdsp STATIC IMPORTED)\nset_target_properties(speexdsp::speexdsp PROPERTIES IMPORTED_LOCATION \"${CMAKE_INSTALL_PREFIX}/lib/libspeexdsp.a\" INTERFACE_INCLUDE_DIRECTORIES \"${CMAKE_INSTALL_PREFIX}/include\")\n")
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/speexdspConfig.cmake" DESTINATION lib/cmake/speexdsp)
