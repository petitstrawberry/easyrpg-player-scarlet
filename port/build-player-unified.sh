#!/bin/bash
# SPDX-License-Identifier: MIT
# Build one Player with runtime UI selection.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
EASYRPG_UNIFIED_SOURCE="${EASYRPG_UNIFIED_SOURCE:-$PWD/Player}"
bash port/build-scarlet-bridge.sh
mkdir -p build-support/player
cmake -S "$EASYRPG_UNIFIED_SOURCE" -B build-player-unified -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" -DSCARLET_USE_LIBCXX=ON -DBUILD_SHARED_LIBS=OFF \
  -DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$PWD/port/scarlet-player-link.cmake" \
  -DPLAYER_TARGET_PLATFORM=Scarlet -DSCARLET_UI_BRIDGE="$PWD/build-player-ui-bridge/libeasyrpg_scarlet_ui.a" \
  -DSCARLET_AUDIO_PROBE_SOURCE= \
  -DPLAYER_AUDIO_BACKEND=ScarletUI -DPLAYER_WITH_FREETYPE=OFF -DPLAYER_WITH_HARFBUZZ=OFF \
  -DPLAYER_AUDIO_RESAMPLER=speexdsp -DPLAYER_WITH_MPG123=ON -DPLAYER_WITH_LIBSNDFILE=OFF \
  -DPLAYER_WITH_OGGVORBIS=OFF -DPLAYER_WITH_OPUS=OFF -DPLAYER_WITH_WILDMIDI=OFF \
  -DPLAYER_WITH_FLUIDSYNTH=OFF -DPLAYER_WITH_FLUIDLITE=OFF -DPLAYER_WITH_XMP=OFF \
  -DPLAYER_WITH_LHASA=OFF -DPLAYER_WITH_NLOHMANN_JSON=OFF -DPLAYER_ENABLE_TESTS=OFF \
  -DPLAYER_ENABLE_BENCHMARKS=OFF >build-support/player/configure.log 2>&1
cmake --build build-player-unified --parallel 2 >build-support/player/build.log 2>&1
python3 port/package-player.py
