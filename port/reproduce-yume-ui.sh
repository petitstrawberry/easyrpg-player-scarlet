#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
mkdir -p build-host-ui/module-cache
/usr/bin/swiftc -module-cache-path build-host-ui/module-cache port/qemu-window.swift -o build-host-ui/qemu-window
EASYRPG_YUME_SOURCE="${EASYRPG_YUME_SOURCE:-$PWD/games/yumenikki-source/extracted/ゆめにっき/ゆめにっき0.10}"
test -f "$EASYRPG_YUME_SOURCE/RPG_RT.ldb"
cmake -S port/fixture -B build-fixture -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DSCARLET_USE_LIBCXX=ON
cmake --build build-fixture --parallel 2
python3 port/mark-fixture.py
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_YUME_GUEST="$(mktemp -d "$PWD/evidence/guest-yume-ui.XXXXXX")"
cp -a Scarlet/bundles/base/fs/. "$EASYRPG_YUME_GUEST/"
mkdir -p "$EASYRPG_YUME_GUEST/bin" "$EASYRPG_YUME_GUEST/etc/sws" "$EASYRPG_YUME_GUEST/games"
# Standard ScarletUI chrome uses its existing M PLUS font from the desktop
# bundle. Keep the font's OFL notice with it; no host font settings change.
mkdir -p "$EASYRPG_YUME_GUEST/share/fonts"
cp Scarlet/bundles/desktop/fs/share/fonts/Mplus1-Regular.ttf \
  Scarlet/bundles/desktop/fs/share/fonts/MPLUS_FONTS_OFL.txt "$EASYRPG_YUME_GUEST/share/fonts/"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/init" "$EASYRPG_YUME_GUEST/init"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/bin/scarlet-ld" "$EASYRPG_YUME_GUEST/bin/"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/rootfs/bin/sws" "$EASYRPG_YUME_GUEST/bin/"
cp "${EASYRPG_PLAYER_BINARY:-evidence/native-player-unified/easyrpg-player}" "$EASYRPG_YUME_GUEST/bin/easyrpg-player"
cp evidence/native-fixture/fixture-tool "$EASYRPG_YUME_GUEST/bin/"
# Keep game data local; never publish the game or the resulting initramfs.
cp -a "$EASYRPG_YUME_SOURCE" "$EASYRPG_YUME_GUEST/games/yume"
printf '[output]\nscale = 1.0\n' > "$EASYRPG_YUME_GUEST/etc/sws/config.toml"
EASYRPG_YUME_CHECK_ARGS=()
EASYRPG_TEST_UI="${EASYRPG_TEST_UI:-scarletui}"
if [[ "$EASYRPG_TEST_UI" != scarletui && "$EASYRPG_TEST_UI" != sdl2 ]]; then
  echo "EASYRPG_TEST_UI must be scarletui or sdl2" >&2; exit 1
fi
printf '%s' "$EASYRPG_TEST_UI" > "$EASYRPG_YUME_GUEST/etc/yume-ui-mode"
if [[ "$EASYRPG_TEST_UI" == sdl2 ]]; then EASYRPG_UI_BACKEND=cpu; fi
if [[ "${EASYRPG_YUME_MODE_TEST:-0}" == 1 ]]; then touch "$EASYRPG_YUME_GUEST/etc/yume-mode-test"; fi
if [[ "${EASYRPG_YUME_AUDIO_TEST:-0}" == 1 ]]; then
  EASYRPG_SAS_BINARY="${EASYRPG_SAS_BINARY:-$EASYRPG_EXISTING_PROJECT/.scarlet/cache/target/319e2609f5c16fad/aarch64-unknown-scarlet/release/sas}"
  cp "$EASYRPG_SAS_BINARY" "$EASYRPG_YUME_GUEST/bin/sas"
  cp "${EASYRPG_AUDIO_PROBE_BINARY:-evidence/native-player-unified/scarlet-audio-probe}" "$EASYRPG_YUME_GUEST/bin/scarlet-audio-probe"
  touch "$EASYRPG_YUME_GUEST/etc/yume-audio-test"
  EASYRPG_YUME_CHECK_ARGS+=(--audio)
  EASYRPG_AUDIO_OUTPUT="${EASYRPG_YUME_OUTPUT:-$PWD/evidence/qemu-yume-ui}"
  mkdir -p "$EASYRPG_AUDIO_OUTPUT"
  export EASYRPG_QEMU_AUDIO_WAV="$EASYRPG_AUDIO_OUTPUT/audio-output.wav"
fi
if [[ "${EASYRPG_UI_BACKEND:-sgfx}" == cpu ]]; then
  touch "$EASYRPG_YUME_GUEST/etc/yume-ui-cpu"
  EASYRPG_YUME_CHECK_ARGS+=(--cpu)
fi
if [[ "${EASYRPG_YUME_SAVE_TEST:-0}" == 1 ]]; then
  touch "$EASYRPG_YUME_GUEST/etc/yume-save-test"
  EASYRPG_YUME_CHECK_ARGS+=(--save-restart)
fi
rustc port/guest-yume-ui-init.rs --target aarch64-unknown-scarlet \
  -C target-feature=+crt-static -C link-arg=--no-dynamic-linker \
  -C opt-level=2 -C panic=abort -o "$EASYRPG_YUME_GUEST/bin/yume-test-init"
EASYRPG_GAME_CHECK=port/check-yume-ui-qemu.py
if [[ "$EASYRPG_TEST_UI" == sdl2 ]]; then
  EASYRPG_GAME_CHECK=port/check-yume-qemu.py
  EASYRPG_YUME_CHECK_ARGS=()
  if [[ "${EASYRPG_YUME_SAVE_TEST:-0}" == 1 ]]; then EASYRPG_YUME_CHECK_ARGS+=(--save-restart); fi
  if [[ "${EASYRPG_YUME_AUDIO_TEST:-0}" == 1 ]]; then EASYRPG_YUME_CHECK_ARGS+=(--audio); fi
fi
python3 "$EASYRPG_GAME_CHECK" --staging "$EASYRPG_YUME_GUEST" \
  --limine-cache "$EASYRPG_EXISTING_PROJECT/.scarlet/images/.cache" \
  --output "${EASYRPG_YUME_OUTPUT:-$PWD/evidence/qemu-yume-ui}" "${EASYRPG_YUME_CHECK_ARGS[@]}"
