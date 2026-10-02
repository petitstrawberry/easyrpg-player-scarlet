#!/bin/bash
# Workspace-only native build. Run with: bash port/reproduce.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
bash port/build-float.sh
export CPATH= C_INCLUDE_PATH= CPLUS_INCLUDE_PATH= OBJC_INCLUDE_PATH=
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_QEMU_OUTPUT="${EASYRPG_QEMU_OUTPUT:-evidence/qemu-reproduced}"
mkdir -p evidence
cargo build --manifest-path Scarlet/user/lib/scarlet-libc/Cargo.toml \
  --target aarch64-unknown-scarlet --release --offline > evidence/reproduce-libc.log 2>&1
cargo build --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml \
  --target aarch64-unknown-scarlet --release --offline > evidence/reproduce-sws.log 2>&1
python3 Scarlet/user/lib/scarlet-libc/tests/check_headers.py > evidence/reproduce-headers.log
cmake -S port/inih -B build-inih -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" > evidence/reproduce-inih.log 2>&1
cmake --build build-inih --parallel 2 >> evidence/reproduce-inih.log 2>&1
cmake --install build-inih >> evidence/reproduce-inih.log 2>&1
# --fresh clears earlier static-try-compile symbol checks. Checks now actually
# link against the workspace's native libc and never borrow host libraries.
cmake --fresh -S SDL2 -B build-sdl2-native -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" \
  -DSDL_SCARLET_VIDEO=ON \
  -DSDL_SHARED=OFF -DSDL_STATIC=ON -DSDL_TEST=OFF -DSDL_TESTS=OFF \
  -DSDL_LIBC=ON -DSDL_AUDIO=OFF -DSDL_THREADS=ON -DSDL_TIMERS=ON \
  -DSDL_JOYSTICK=OFF -DSDL_HAPTIC=OFF -DSDL_SENSOR=OFF -DSDL_POWER=OFF \
  -DSDL_LOADSO=OFF -DSDL_OPENGL=OFF -DSDL_OPENGLES=OFF -DSDL_VULKAN=OFF \
  -DSDL_RENDER=ON -DSDL_DUMMYVIDEO=ON -DSDL_OFFSCREEN=OFF > evidence/reproduce-sdl.log 2>&1
cmake --build build-sdl2-native --parallel 2 >> evidence/reproduce-sdl.log 2>&1
cmake --install build-sdl2-native >> evidence/reproduce-sdl.log 2>&1
python3 port/build-probe.py
python3 port/build-probe.py --deps
cargo build --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml \
  --target aarch64-unknown-scarlet --release --offline > evidence/reproduce-sws.log 2>&1
EASYRPG_GUEST_ROOT="$(mktemp -d "$PWD/evidence/guest-reproduced.XXXXXX")"
cp -a Scarlet/bundles/base/fs/. "$EASYRPG_GUEST_ROOT/"
mkdir -p "$EASYRPG_GUEST_ROOT/bin"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/init" "$EASYRPG_GUEST_ROOT/init"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/bin/scarlet-ld" "$EASYRPG_GUEST_ROOT/bin/"
cp "$EASYRPG_EXISTING_PROJECT/bsp/target/aarch64-unknown-none-elf/release/scarlet" evidence/guest-kernel
rustc port/guest-init.rs --target aarch64-unknown-scarlet \
  -C target-feature=+crt-static -C link-arg=--no-dynamic-linker \
  -C opt-level=2 -C panic=abort -o "$EASYRPG_GUEST_ROOT/bin/easyrpg-test-init"
cp evidence/native-probe/easyrpg-native-probe "$EASYRPG_GUEST_ROOT/bin/"
cp evidence/native-deps/easyrpg-native-deps "$EASYRPG_GUEST_ROOT/bin/"
python3 Scarlet/tools/loader-smoke/run-qemu.py --arch aarch64 --accel hvf \
  --kernel evidence/guest-kernel --staging "$EASYRPG_GUEST_ROOT" \
  --output "$EASYRPG_QEMU_OUTPUT" --limine-cache "$EASYRPG_EXISTING_PROJECT/.scarlet/images/.cache" \
  --cmdline "console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/easyrpg-test-init" \
  --timeout 60 > evidence/reproduce-qemu.log 2>&1
cat "$EASYRPG_QEMU_OUTPUT/result.json"
