#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
if [[ "${1:-}" != --existing-build ]]; then
  bash port/build-player.sh
fi
python3 port/mark-player.py
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_PLAYER_GUEST="$(mktemp -d "$PWD/evidence/guest-player.XXXXXX")"
cp -a Scarlet/bundles/base/fs/. "$EASYRPG_PLAYER_GUEST/"
mkdir -p "$EASYRPG_PLAYER_GUEST/bin" "$EASYRPG_PLAYER_GUEST/etc/sws"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/init" "$EASYRPG_PLAYER_GUEST/init"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/bin/scarlet-ld" "$EASYRPG_PLAYER_GUEST/bin/"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/rootfs/bin/sws" "$EASYRPG_PLAYER_GUEST/bin/"
cp evidence/native-player/easyrpg-player "$EASYRPG_PLAYER_GUEST/bin/"
printf '[output]\nscale = 1.0\n' > "$EASYRPG_PLAYER_GUEST/etc/sws/config.toml"
rustc port/guest-player-init.rs --target aarch64-unknown-scarlet \
  -C target-feature=+crt-static -C link-arg=--no-dynamic-linker \
  -C opt-level=2 -C panic=abort -o "$EASYRPG_PLAYER_GUEST/bin/player-test-init"
python3 port/check-player-qemu.py --staging "$EASYRPG_PLAYER_GUEST" \
  --limine-cache "$EASYRPG_EXISTING_PROJECT/.scarlet/images/.cache" \
  --output "${EASYRPG_PLAYER_OUTPUT:-$PWD/evidence/qemu-player}"
