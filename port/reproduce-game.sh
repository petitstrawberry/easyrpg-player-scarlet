#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
cmake -S port/fixture -B build-fixture -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DSCARLET_USE_LIBCXX=ON
cmake --build build-fixture --parallel 2
python3 port/mark-fixture.py
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_GAME_GUEST="$(mktemp -d "$PWD/evidence/guest-game.XXXXXX")"
cp -a Scarlet/bundles/base/fs/. "$EASYRPG_GAME_GUEST/"
mkdir -p "$EASYRPG_GAME_GUEST/bin" "$EASYRPG_GAME_GUEST/etc/sws" "$EASYRPG_GAME_GUEST/games/fixture"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/init" "$EASYRPG_GAME_GUEST/init"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/bin/scarlet-ld" "$EASYRPG_GAME_GUEST/bin/"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/rootfs/bin/sws" "$EASYRPG_GAME_GUEST/bin/"
cp evidence/native-player/easyrpg-player evidence/native-fixture/fixture-tool "$EASYRPG_GAME_GUEST/bin/"
printf '[output]\nscale = 1.0\n' > "$EASYRPG_GAME_GUEST/etc/sws/config.toml"
python3 port/fixture/assets.py "$EASYRPG_GAME_GUEST/games/fixture"
cp port/fixture/LICENSE "$EASYRPG_GAME_GUEST/games/fixture/"
rustc port/guest-game-init.rs --target aarch64-unknown-scarlet \
  -C target-feature=+crt-static -C link-arg=--no-dynamic-linker \
  -C opt-level=2 -C panic=abort -o "$EASYRPG_GAME_GUEST/bin/game-test-init"
python3 port/check-game-qemu.py --staging "$EASYRPG_GAME_GUEST" \
  --limine-cache "$EASYRPG_EXISTING_PROJECT/.scarlet/images/.cache" \
  --output "${EASYRPG_GAME_OUTPUT:-$PWD/evidence/qemu-game}"
