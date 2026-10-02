#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
bash port/build-sdl2.sh
source env.sh
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_QEMU_OUTPUT="${EASYRPG_QEMU_OUTPUT:-evidence/qemu-sdl-reproduced}"
EASYRPG_SWS_GUEST="$(mktemp -d "$PWD/evidence/guest-sws.XXXXXX")"
cp -a Scarlet/bundles/base/fs/. "$EASYRPG_SWS_GUEST/"
mkdir -p "$EASYRPG_SWS_GUEST/bin" "$EASYRPG_SWS_GUEST/etc/sws"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/init" "$EASYRPG_SWS_GUEST/init"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/bin/scarlet-ld" "$EASYRPG_SWS_GUEST/bin/"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/rootfs/bin/sws" "$EASYRPG_SWS_GUEST/bin/"
cp "$EASYRPG_EXISTING_PROJECT/bsp/target/aarch64-unknown-none-elf/release/scarlet" evidence/guest-sws-kernel
printf '[output]\nscale = 1.0\n' > "$EASYRPG_SWS_GUEST/etc/sws/config.toml"
python3 port/build-probe.py --sws
cp evidence/native-sws/sdl2-native-sws-probe "$EASYRPG_SWS_GUEST/bin/"
rustc port/guest-sws-init.rs --target aarch64-unknown-scarlet \
  -C target-feature=+crt-static -C link-arg=--no-dynamic-linker \
  -C opt-level=2 -C panic=abort -o "$EASYRPG_SWS_GUEST/bin/sdl-sws-test-init"
python3 port/check-sws-qemu.py --output "$EASYRPG_QEMU_OUTPUT" \
  --staging "$EASYRPG_SWS_GUEST" --kernel evidence/guest-sws-kernel \
  --limine-cache "$EASYRPG_EXISTING_PROJECT/.scarlet/images/.cache"
