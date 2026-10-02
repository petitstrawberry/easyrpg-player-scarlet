#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_NATIVE_CACHE="$EASYRPG_EXISTING_PROJECT/.scarlet/cache/target/774b428ec77818cc/aarch64-unknown-scarlet/release/deps"
EASYRPG_GPU_OUTPUT="${EASYRPG_GPU_OUTPUT:-evidence/qemu-gpu-display}"
mkdir -p evidence/native-gpu
# Reuse immutable compiled native crates from the existing Vulkan demo, not the
# unrelated dirty SGFX checkout. Exact input hashes recorded beside the result.
OUT_DIR="$PWD/port/vulkan-probe/shaders" rustc --edition=2024 port/vulkan-probe/main.rs \
  --target aarch64-unknown-scarlet -C target-feature=+crt-static \
  -C link-arg=--no-dynamic-linker -C opt-level=2 -C panic=abort \
  -L "dependency=$EASYRPG_NATIVE_CACHE" \
  -L "dependency=$EASYRPG_NATIVE_CACHE/../../../release/deps" \
  --extern "ash=$EASYRPG_NATIVE_CACHE/libash-ec12c101d8a339c5.rlib" \
  --extern "vulkan_sgfx=$EASYRPG_NATIVE_CACHE/libvulkan_sgfx-cf3b662b633cf084.rlib" \
  --extern "scarlet_sys=$EASYRPG_NATIVE_CACHE/libscarlet_sys-f942e7e29bf4dbb2.rlib" \
  -L "native=$PWD/sysroot/lib" -l static=SDL2 -l static=sws_client_c -l static=scarlet_compat -l static=scarlet_float -l static=scarlet_c \
  -o evidence/native-gpu/sdl-gpu-probe > evidence/native-gpu/build.log 2>&1
python3 Scarlet/tools/elf_audit.py --machine aarch64 --scarlet evidence/native-gpu/sdl-gpu-probe > evidence/native-gpu/elf-audit.json
EASYRPG_GPU_GUEST="$(mktemp -d "$PWD/evidence/guest-gpu.XXXXXX")"
cp -a Scarlet/bundles/base/fs/. "$EASYRPG_GPU_GUEST/"
mkdir -p "$EASYRPG_GPU_GUEST/bin" "$EASYRPG_GPU_GUEST/etc/sws"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/init" "$EASYRPG_GPU_GUEST/init"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/bin/scarlet-ld" "$EASYRPG_GPU_GUEST/bin/"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/rootfs/bin/sws" "$EASYRPG_GPU_GUEST/bin/"
cp evidence/native-gpu/sdl-gpu-probe "$EASYRPG_GPU_GUEST/bin/"
printf '[output]\nscale = 1.0\n' > "$EASYRPG_GPU_GUEST/etc/sws/config.toml"
rustc port/guest-gpu-init.rs --target aarch64-unknown-scarlet \
  -C target-feature=+crt-static -C link-arg=--no-dynamic-linker \
  -C opt-level=2 -C panic=abort -o "$EASYRPG_GPU_GUEST/bin/sdl-gpu-test-init"
python3 port/check-gpu-qemu.py --staging "$EASYRPG_GPU_GUEST" \
  --output "$EASYRPG_GPU_OUTPUT" --limine-cache "$EASYRPG_EXISTING_PROJECT/.scarlet/images/.cache"
