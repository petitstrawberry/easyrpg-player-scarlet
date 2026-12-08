# Building

## Requirements

The source build targets AArch64 Scarlet and currently uses the existing Apple Silicon Mac
development environment. Run it from a Scarlet development shell with these tools on `PATH`:

- Python 3.12 or newer, Git and Bash
- CMake, Ninja, Meson, Make and pkg-config
- LLVM/Clang and LLD 21.1.8, including `llvm-ar`, `llvm-nm`, `llvm-ranlib` and `llvm-strip`
- The Scarlet Rust toolchain with the `aarch64-unknown-scarlet` standard library

The pinned sources are recorded in [sources.lock.json](../sources.lock.json).
The ScarletUI/SAS bridge builds its own dependencies through Cargo using its committed lockfile.
It does not require an existing Scarlet project crate cache.

## Configure the environment

The Scarlet development shell supplies `SCARLET_RUST_TOOLCHAIN` and `SCARLET_PROBE_CC`.
The bundle searches for the pinned LLVM source near the consuming project and its kernel
checkout, and downloads the pinned revision into the project cache if no matching checkout is found.

To override these defaults, export the relevant paths:

```sh
export SCARLET_RUST_TOOLCHAIN=/path/to/scarlet-rust-toolchain
export SCARLET_PROBE_CC=/path/to/llvm-21/bin/clang
export EASYRPG_LLVM_SOURCE=/path/to/llvm-project
```

`EASYRPG_LLVM_SOURCE` must contain `libc`, `libcxx` and `runtimes`.
Alternatively, put these exports in a local shell file and set:

```sh
export EASYRPG_BUNDLE_ENV=/absolute/path/to/easyrpg-build-env.sh
```

The bundle reads this file only in its source-build subprocess.

## Build through a bundle

Add this repository's `bundle.toml` to your project as described in the [README](../README.md), then run:

```sh
cargo scarlet image --project /path/to/scarlet-project --release
```

The adapter fetches pinned sources and builds the C/C++ runtime, dependencies, ScarletUI/SAS bridge
and Player in the consuming project's `.scarlet/cache/easyrpg-player/<recipe hash>/` directory.
It installs the resulting executable at `/bin/easyrpg-player` in the image.

The bundle's checkout is used as source only. Build artifacts and compiler logs remain in the
consuming project's cache. Removing the project cache removes these generated files.

The script adapter still runs each time, but a successful source build records
its inputs and executable hash in `dist/build-cache.json`. An unchanged build
reuses the validated Player without source fetching, CMake configuration or
compilation. Recipe/source changes, compiler or target-runtime changes, build
flags and environment-file changes invalidate it. Missing or modified executables
and incomplete builds do not count as cache hits. The first build after updating the recipe creates a new
cache; subsequent image builds reuse it.

Recipe updates reuse an existing workspace with identical pinned sources. Cargo and Ninja
rebuild changed compiler inputs; the finished-executable stamp must match before a build is skipped.

Set `EASYRPG_BUNDLE_REBUILD=1` to force a source build. The finished executable
is still checked as an AArch64 Scarlet ELF before installing it.

For an existing Player executable, set `EASYRPG_BUNDLE_BINARY` instead. You can also set
`EASYRPG_BUNDLE_SHA256` to its expected SHA-256. The adapter checks the hash when provided
and always requires an AArch64 Scarlet executable. Native dynamic executables use
`/bin/scarlet-ld`, with no shared-library dependencies or TLS.

## Build from a checkout

For a direct checkout build, export the build paths above, or put them in the gitignored
`env.local.sh` in the checkout. The bundle's automatic project detection is not used by this path.
Then run from the repository root:

```sh
python3 fetch-sources.py
bash -c 'source env.sh; cargo fetch --manifest-path ScarletSDK/scarlet-libc/Cargo.toml --target aarch64-unknown-scarlet'
bash -c 'source env.sh; cargo fetch --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml --target aarch64-unknown-scarlet'
bash -c 'source env.sh; cargo fetch --locked --manifest-path port/scarlet-ui/Cargo.toml --target aarch64-unknown-scarlet'
bash port/build-player.sh
```

The executable is written to `dist/easyrpg-player`. Build directories, compiler logs in
`build-support/`, the sysroot and Cargo caches are excluded from Git.

`fetch-sources.py --verify-only` checks existing sources. For an offline Git mirror,
use `--local-git-root /path/to/mirrors`; archive downloads must already be cached under `downloads/`.
An optional `--with-llvm` fetches the pinned LLVM source into `deps/llvm-project`.
Set `EASYRPG_LLVM_SOURCE` to that path before building.

## Build with Nix

On an Apple Silicon Mac, the flake builds the same Player without a development shell:

```sh
nix build .#scarlet-aarch64
```

It fetches every source pinned in [sources.lock.json](../sources.lock.json), including the LLVM
source, vendors the locked Cargo dependencies, and runs `port/build-player.sh` offline. The result
holds `bin/easyrpg-player`, the tree this bundle installs, for Scarlet images to compose.
