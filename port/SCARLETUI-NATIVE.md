# Native ScarletUI presentation for EasyRPG

This experiment is separate from the verified software SDL2 Player. The sources
are in `Player-scarlet-ui`, branch `prototype/scarlet-ui`; the original Player
checkout and `evidence/native-player/easyrpg-player` remain intact.

## Display path

`Player's 320×240 pixman bitmap → Rust bridge → ScarletUI paint backend → SGFX → SWS`.

The Player still renders RPG Maker graphics on the CPU at the game's resolution.
Each frame uploads only the small BGRA source (307,200 bytes at 320×240). SGFX
samples a retained texture with nearest filtering, draws the enlarged image and
black margins, and shares the window render target with SWS. The SGFX path does
not run the CPU scaling loop. This is framebuffer presentation, not a new GPU
implementation of the RPG renderer.

Full screen uses the existing SWS API. On the 1280×800 guest display, the 4:3 game
fills the height (logical viewport x=106.667, y=0, w=1066.667, h=800; GPU integer
edges truncate to pixels). F4 toggles full screen, and F5 cycles 2×/3× windows.
Physical SWS key events preserve arrows, the keypad, and standalone modifiers.
Alt+F4 exits. Native SGFX errors produce a nonzero Player exit; they are not
treated as a successful frame.

The adapter now hosts ScarletUI's existing `Window<Spacer>` element for its
standard titlebar, controls, layout, border, and default 10-pixel corner radius.
The Player still owns timing; the fixed window tree is painted by the existing
render objects rather than adding another application event loop. Standard
mouse events emit close, maximize/restore, minimize, and interactive-move
requests to the existing SWS platform methods. Element updates retain control
state across resize/title changes. A 2× game content area is 640×480 inside a
642×513 surface (one-pixel border, 32-pixel titlebar).

The visible title always contains `EasyRPG Player`; the game sets it to
`ゆめにっき - EasyRPG Player`. ScarletUI's existing M PLUS font and OFL notice
are copied from the pinned Scarlet desktop bundle into the test guest.
The SWS surface is advertised as non-opaque, the window clear is transparent,
and standard rounded clipping covers both chrome and game pixels. Painting
follows ScarletUI's order: window background, push clip, children and game,
window border overlay, then pop clip. Drawing the opaque game after the
border had erased the lower curved edge; the border now remains above the
content. The four outer corners show the actual desktop. Full screen hides the chrome and uses
a black clear without rounded clipping. The platform title metadata setter
remains a no-op, but the visible standard titlebar updates correctly.

The exit shortcut is handled on its key-down edge, including when press and
release arrive in the same event poll. This avoids missing short CPU-mode
shortcuts. The test guest also allows QMP to release the shortcut keys before
publishing its terminal success marker.

The existing `DrawBuffer`/`DrawBufferRect` commands copy images at their source
size. Two isolated ScarletUI crates under `deps/scarlet-ui-display` add one
`paint_scaled_buffer` extension and a nearest sampler, reusing the existing
texture cache, upload, geometry, submission, and shared-image lifecycle. Other
paint commands retain their existing behavior. Surface configure events must
be acknowledged with `PlatformWindow::resize` before resizing the SGFX backend;
otherwise SWS correctly rejects an image whose backing extent does not match.

The base is ScarletUI `e6e00f11c95de371057899ec05b7a832d04adc7f`, matching the
existing native crates. The current original ScarletUI checkout at `91238ed`
is not edited. Core, SGFX, native SWS client/protocol, Rust std, and other native
libraries are reused from fixed inputs. `native-player-ui/result.json` records
library hashes. This display path uses SGFX directly; the earlier separate
Vulkan/SDL interoperability probe is preserved.

An explicit CPU fallback is available. It uses ScarletUI's CPU paint backend
and performs nearest scaling into a full window buffer only in that mode. The
separate original SDL2 software binary also remains available.

## Build and reproduce

The existing workspace sysroot/dependencies from `port/build-player.sh` and the
immutable native crate cache from the original Scarlet project are required.
No packages or global settings are installed or changed.

```sh
bash port/build-audio-deps.sh
bash port/build-player-ui.sh
/usr/bin/swiftc -module-cache-path build-host-ui/module-cache \
  port/qemu-window.swift -o build-host-ui/qemu-window
EASYRPG_YUME_OUTPUT=evidence/qemu-yume-ui-rerun EASYRPG_YUME_SAVE_TEST=1 \
  bash port/reproduce-yume-ui.sh
EASYRPG_UI_BACKEND=cpu EASYRPG_YUME_OUTPUT=evidence/qemu-yume-ui-cpu-rerun \
  bash port/reproduce-yume-ui.sh
```

Use a fresh output directory. The official Yume Nikki 0.10 data stays local at
the previously authorized `games/yumenikki-source/extracted/ゆめにっき/ゆめにっき0.10`
path, or set `EASYRPG_YUME_SOURCE`. Do not publish the game, boot image, or
initramfs. The test launches its own 1-vCPU, 2-GiB HVF QEMU with no host filesystem
share or network and stops only its own process group.

Cocoa GL exposes no QMP CPU surface. GPU evidence therefore uses Mac capture of
the exact dedicated QEMU process's window, including Retina pixels and the Mac
window header. The helper filters out menu/zero-sized windows and hides this
test's QEMU application to keep host keyboard input out of the automatic test.
It never captures another application's window. Pixel checks measure the real
title logo's width and centering; serial size messages alone are insufficient.
`port/window-corners.py` also checks the real circular silhouette against the
standard radius and checks the bottom border in every row of both arcs.
Four transparent corner pixels alone failed to detect the earlier erased
border; this stronger check rejects both earlier SGFX and CPU screenshots.
The test waits for Map0003 before finishing the introduction and uses observed
sprite positions to approach the desk. Input traces are enabled only by the
guest harness's `EASYRPG_SCARLET_UI_TRACE_INPUT=1` environment variable.

## Initial display result, before standard chrome

The final native Player SHA-256 is
`5a7162f1f13e35cbf880c0d742dad1b9fe9e72b0a3102d4d7fa8557d6f82c55c`.
`evidence/qemu-yume-ui-final/display-result.json` is PASS (177.002 seconds).
The actual title image was enlarged and centered; F4 switched to a 2× window
and restored full screen. Official Yume Nikki 0.10 reached its introduction,
Map0003, movement, menu, desk Save01, normal Player exit, a new Player process,
Continue/load, the saved room, and another normal exit. Native liblcf parsed
Save01 both times: map=3, x=12, y=6, actors=1, steps=4. The left key after loading
changed the seated character's facing; displacement was not asserted.

`evidence/qemu-yume-ui-cpu-exit/display-result.json` is PASS (54.708 seconds)
with the same binary. It checks full screen/window/full screen, the title,
new game, room movement, menu, and exit. Save/load was tested on the SGFX path.
`evidence/native-ui-progress.json` records hashes of the exact guest binaries,
reports, captures, source patches, and scripts. The old software SDL Player's
hash is unchanged.

`evidence/native-player-ui/yumenikki-scarletui-fullscreen.png` is an actual room
capture from the earlier successful `qemu-yume-ui-controlled` SGFX run, before
the final short Alt+F4 input correction. Its source Player hash and capture time
are recorded in `evidence/library-yume-ui.json`. The screenshot is in Library
as `libfile_9911de2cfe808191812897bbdde8cb77`. Final-binary captures, including
the full-screen title and room, are retained under `qemu-yume-ui-final`.

That initial binary and its native audit are preserved under
`evidence/native-player-ui-before-chrome`. The current build in
`evidence/native-player-ui` includes the standard window integration.

## Standard window integration verified

The pre-audio static native Player SHA-256 is
`1bca262b30670f3b52bb42c99a58f0fdf3e48e3169ffdb57843d6f5f9caa1403`.
`evidence/qemu-yume-ui-corner-order/display-result.json` is PASS (191.781 s),
and `qemu-yume-ui-corner-order-cpu/display-result.json` is PASS (60.810 s), both
with that exact binary. Actual display pixels confirm the application title
glyphs, the circular silhouette, desktop color through all four corners,
and continuous lower curved borders. Mouse clicks on
the standard maximize/restore buttons produce SWS managed extents of
1260×780 and 642×513. F4 returns to a frame-free 1280×800 full-screen surface.

On SGFX, Yume Nikki's room movement/menu, desk Save01, normal exit via Alt+F4,
new Player process, Continue/load, saved room, and normal exit via the standard
close button all pass. Both native save parses report map=3, x=12, y=6,
actors=1, steps=4. CPU fallback checks window/title/corners, maximize/restore,
full-screen switching, title/new game/room movement/menu, and keyboard exit.
Save/load and the close button are covered on SGFX. Minimize and titlebar
drag are connected but not asserted by these automated tests.

The previous `qemu-yume-ui-rounded-final` / `qemu-yume-ui-rounded-cpu`
runs passed the functional tests but had an erased lower border: the opaque
game was painted after the border. Those captures fail the new border check
in `evidence/corner-regression-before.json`. The fix changes the bridge's
paint order, with no SGFX geometry or original ScarletUI checkout changes.
The old binary and audit remain in `native-player-ui-before-corner-order-fix`.

Exact guest inputs, the M PLUS font/notice, screenshots, and code hashes are
recorded in `evidence/native-ui-integration-progress.json`. The source patch
and pinned-source acquisition were checked against fresh upstream trees.
The UI screenshot shared for this revision is
`evidence/native-player-ui/yumenikki-scarletui-rounded-window.png`, copied
unchanged from the successful SGFX run's `yume-title-window.png`.
Library identity: `libfile_0dc6d7831b84819188a9ddee9064b3cc`; its local
identity, source capture, and tested binary are recorded in
`evidence/library-yume-ui-rounded.json`.

## Limits

Native SAS audio and WAV/MP3/FM MIDI are now connected; see `AUDIO-NATIVE.md`
for the separate audio regression and recording evidence. The pre-audio
binary/audit remain in `evidence/native-player-ui-before-audio`.
Full maps/events and real GPU hardware throughput
are not certified. Game drawing remains CPU pixman; only scaling/presentation
use SGFX. CPU fallback intentionally scales on the CPU. Standard ScarletUI
widget chrome is now used; minimize/titlebar drag are wired but are not part of
the automated regression. The platform title metadata setter is a no-op.
Player process restart/save/load
does not establish persistence across a Scarlet OS reboot. The libc++ build
still excludes exceptions/RTTI/wide characters and non-C/POSIX locales.

Failed initial configure, unscaled-image, capture-selection, and navigation
runs are retained separately. They must not be counted as completed execution.

## Private source preservation

The separately prepared source repository is
`private-src/easyrpg-scarlet-native`, with the authorized private destination
`https://github.com/petitstrawberry/easyrpg-player-scarlet`. Only port source, reviewable patches,
pinned dependency acquisition, license notices and text verification are
eligible for the private push. Game data, game screenshots, VM images, native
binaries, build/cache trees and credentials are excluded. `fetch-sources.py`
was exercised against fresh pinned public trees and archive checksums; patches
were checked in both directions. Full native dependency/cache reconstruction
from a clean machine remains unverified; the verified path uses the existing
Scarlet toolchain and immutable native project inputs.
