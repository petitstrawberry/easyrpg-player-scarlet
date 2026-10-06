#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
: "${EASYRPG_LLVM_SOURCE:?Set to the LLVM source used by the Scarlet runtime}"
bash port/build-float.sh
bash port/build-compat.sh
cargo build --manifest-path Scarlet/user/lib/scarlet-libc/Cargo.toml \
  --target aarch64-unknown-scarlet --features external-format --release --offline > build-support/cxx-libc-build.log 2>&1
cmake --fresh -S "$EASYRPG_LLVM_SOURCE/runtimes" -B build-libcxx -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" \
  -DLLVM_ENABLE_RUNTIMES=libcxx -DLLVM_ENABLE_PIC=ON -DLIBCXX_CXX_ABI=none \
  -DLIBCXX_ENABLE_SHARED=OFF -DLIBCXX_ENABLE_STATIC=ON \
  -DLIBCXX_SHARED_OUTPUT_NAME=cxx-shared-disabled \
  -DLIBCXX_ENABLE_EXCEPTIONS=OFF -DLIBCXX_ENABLE_RTTI=OFF \
  -DLIBCXX_ENABLE_THREADS=ON -DLIBCXX_HAS_PTHREAD_API=ON -DLIBCXX_ENABLE_FILESYSTEM=ON \
  -DLIBCXX_ENABLE_LOCALIZATION=ON -DLIBCXX_ENABLE_WIDE_CHARACTERS=OFF \
  -DLIBCXX_EXTRA_SITE_DEFINES=_LIBCPP_PROVIDES_DEFAULT_RUNE_TABLE \
  -DLIBCXX_ENABLE_RANDOM_DEVICE=OFF -DLIBCXX_ENABLE_TIME_ZONE_DATABASE=OFF \
  -DLIBCXX_ENABLE_NEW_DELETE_DEFINITIONS=ON -DLIBCXX_INCLUDE_TESTS=OFF \
  -DLIBCXX_ADDITIONAL_COMPILE_FLAGS=-D_LIBCPP_HAS_CLOCK_GETTIME \
  -DLIBCXX_HAS_RT_LIB=OFF -DLIBCXX_HAS_PTHREAD_LIB=OFF \
  -DLIBCXX_HAS_ATOMIC_LIB=OFF -DLIBCXX_HAS_GCC_S_LIB=OFF \
  > build-support/libcxx-configure-current.log 2>&1
cmake --build build-libcxx --parallel 2 > build-support/libcxx-build-current.log 2>&1
python3 port/complete-libcxx.py
cmake --install build-libcxx > build-support/libcxx-install-current.log 2>&1
