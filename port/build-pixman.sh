#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
python3 port/pixman-cross.py
meson setup --wipe build-pixman deps/pixman-0.44.2 --cross-file build-support/pixman-cross.ini \
  --prefix "$PWD/sysroot" --libdir lib --buildtype release -Ddefault_library=static \
  -Dtests=disabled -Ddemos=disabled -Dlibpng=disabled -Dgtk=disabled -Dopenmp=disabled \
  -Dmmx=disabled -Dsse2=disabled -Dssse3=disabled -Dvmx=disabled -Dloongson-mmi=disabled \
  -Darm-simd=disabled -Dneon=disabled -Da64-neon=disabled -Dmips-dspr2=disabled \
  -Drvv=disabled -Dtls=disabled >build-support/pixman-configure.log 2>&1
meson compile -C build-pixman -j2 >build-support/pixman-build.log 2>&1
meson install -C build-pixman >build-support/pixman-install.log 2>&1
