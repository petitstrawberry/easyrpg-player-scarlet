# EasyRPG Player for Scarlet

Play RPG Maker 2000 and 2003 games on Scarlet OS with [EasyRPG Player](https://github.com/EasyRPG/Player).
This repository provides an AArch64 application bundle for `cargo-scarlet`.

The default interface uses ScarletUI window decorations and SGFX for presentation and scaling.
An SDL2 interface and a CPU rendering fallback are also available. Audio uses Scarlet's SAS service,
with support for WAV, MP3 and MIDI through the built-in FM synthesizer.

## Install with cargo-scarlet

Add the bundle to your Scarlet project's `scarlet.toml`:

```toml
[[images.rootfs.layers]]
kind = "bundle"
source = { git = "https://github.com/petitstrawberry/easyrpg-player-scarlet.git", branch = "main" }
```

For a local checkout, use `path = "../easyrpg-player-scarlet/bundle.toml"` instead of `source`.
Paths are relative to the project manifest. To pin the bundle definition, replace `branch` with
`rev = "<full commit SHA>"`.

Configure the [build environment](docs/BUILD.md), then generate your project image:

```sh
cargo scarlet image --project /path/to/scarlet-project --release
```

The bundle installs `/bin/easyrpg-player`. Your project must provide SWS/SGFX for the desktop
and SAS for audio. Game data is supplied separately.

If you already have a built Player, you can use it directly:

```sh
EASYRPG_BUNDLE_BINARY=/absolute/path/to/easyrpg-player \
cargo scarlet image --project /path/to/scarlet-project --release
```

Python 3.12 or newer is required for both installation methods. Source builds currently require
the custom Scarlet Rust toolchain and an existing ScarletUI crate cache; see [Building](docs/BUILD.md)
for the required tools and configuration.

## Run a game

Copy the game directory, including `RPG_RT.ldb` and `RPG_RT.lmt`, into your Scarlet filesystem:

```sh
easyrpg-player --project-path /games/my-game
```

Use `--fullscreen` to start in fullscreen mode. Saves are written to the game directory by default.
To use a separate, existing save directory:

```sh
easyrpg-player --project-path /games/my-game --save-path /home/user/saves/my-game --fullscreen
```

## Display and audio options

The same executable supports these environment variables:

| Variable | Values | Default |
| --- | --- | --- |
| `EASYRPG_UI` | `scarletui`, `sdl2` | `scarletui` |
| `SCARLET_UI_BACKEND` | `sgfx`, `cpu` (ScarletUI only) | `sgfx` |
| `EASYRPG_AUDIO` | `sas`, `off` | `sas` |

Use the CPU fallback:

```sh
SCARLET_UI_BACKEND=cpu easyrpg-player --project-path /games/my-game
```

Use SDL2's Scarlet software backend:

```sh
EASYRPG_UI=sdl2 SDL_VIDEODRIVER=scarlet SDL_RENDER_DRIVER=software \
easyrpg-player --project-path /games/my-game
```

Set `EASYRPG_AUDIO=off` to disable audio. Unknown UI or audio values are rejected.

## Sources and licensing

The application is based on EasyRPG Player 0.8.1. Component changes live in the `scarlet` branches
of [Player](https://github.com/petitstrawberry/Player/tree/scarlet),
[SDL](https://github.com/petitstrawberry/SDL/tree/scarlet),
[liblcf](https://github.com/petitstrawberry/liblcf/tree/scarlet) and
[fmt](https://github.com/petitstrawberry/fmt/tree/scarlet).
[sources.lock.json](sources.lock.json) pins the component and Scarlet/ScarletUI source revisions.

EasyRPG Player is licensed under GPL-3.0-or-later. Dependencies retain their own licenses;
see [Third-party notices](THIRD-PARTY.md).
