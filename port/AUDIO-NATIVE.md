# Native Scarlet audio for EasyRPG

The ScarletUI Player uses EasyRPG's existing `GenericAudio` mixer and decoders.
The native C++ adapter holds the mixer mutex across each callback. The existing
native Rust SAS client connects to `/tmp/sas.sock` and feeds its shared PCM ring;
no new audio server, device driver, mixer, or SDL implementation is introduced.

`EasyRPG mixer → native SAS client → existing SAS → /dev/audio0 → virtio-sound`.

The client format is 48 kHz, signed 16-bit little-endian stereo. It submits
480-frame blocks to a 3,840-frame ring. SAS uses its existing 960-frame output
period and 9,600-frame device ring. Backpressure pauses the worker. Shutdown
stops and joins it before the C++ mixer is destroyed, attempts a bounded drain,
and drops its mapping/socket. A closed ring or short write is reported as a
failure. Missing SAS reports a warning and falls back to `EmptyAudio`;
`--no-audio` also retains the silent path. Audio tests require a working SAS
stream and actual device output, so silent fallback cannot pass them.

Formats needed by the authorized official Yume Nikki 0.10 data:

| Input | Native decoder |
| --- | --- |
| WAV BGM and effects | Player's built-in dr_wav |
| MP3 BGM | mpg123 1.33.7 static generic decoder |
| MIDI BGM | Player's built-in FM MIDI synthesis |
| Rate and pitch conversion | SpeexDSP 1.2.1 scalar resampler |

Only the Speex resampler and mpg123 decoder are built. No host audio output
library or command-line tools are installed. The native compatibility archive
now provides C `atexit` using its existing synchronized C++ finalizer list.
The probe checks reverse registration order at process exit, including the
mpg123 library shutdown path. All changes stay within this workspace.

The cached SAS client was built with a separate no_std core. The adapter builds
the pinned SAS client/protocol with their existing `std` feature locally,
against the same native OS crate used by ScarletUI. This avoids mixing Rust
core runtimes. The server is reused as an immutable prebuilt native input from
the existing project. Evidence records its exact SHA-256, not a fresh server
build claim.

## Build and reproduce

Requires the sysroot, pinned sources, native Rust toolchain and immutable
ScarletUI crates described in `SCARLETUI-NATIVE.md` and `docs/REPRODUCE.md`.

```sh
bash port/build-audio-deps.sh
bash port/build-player-ui.sh
EASYRPG_YUME_AUDIO_TEST=1 EASYRPG_YUME_SAVE_TEST=1 \
EASYRPG_YUME_OUTPUT=evidence/qemu-yume-ui-audio-rerun \
  bash port/reproduce-yume-ui.sh
EASYRPG_YUME_AUDIO_TEST=1 EASYRPG_UI_BACKEND=cpu \
EASYRPG_YUME_OUTPUT=evidence/qemu-yume-ui-audio-cpu-rerun \
  bash port/reproduce-yume-ui.sh
python3 port/record-audio-evidence.py
```

Use fresh output directories; the recorder script expects the saved final-run
names `qemu-yume-ui-audio-final` and `qemu-yume-ui-audio-cpu-final`.
Set `EASYRPG_YUME_SOURCE` for a different authorized local game location and
`EASYRPG_SAS_BINARY` for a different prebuilt server location. The verified
server path is the existing project's
`.scarlet/cache/target/319e2609f5c16fad/aarch64-unknown-scarlet/release/sas`.

Each isolated HVF guest has one vCPU, 2 GiB RAM, its own QMP endpoint, and no
host filesystem share or network. The audio device has one playback stream
and writes to this run's QEMU WAV backend. No host microphone or speaker
configuration is changed. Other QEMU instances are untouched. SAS master
volume remains the isolated server's default 25%.

The guest first plays real local WAV, MP3, MIDI and WAV SE inputs through the
same mixer and output adapter. It asserts decoder energy, playback progress,
pause/resume, pitch/volume/balance changes, fade, clean shutdown and C finalizers.
It then starts the actual Player with audio enabled and drives the existing
window/fullscreen/title/corner/movement/menu regression. SGFX additionally
checks Save01, normal exit, a new Player process, Continue/load and window close.

`audio-result.json` measures actual virtual-device PCM, each BGM phase, stream
consumption and shutdown. `display-result.json` is PASS only when both the
audio checks and game/UI checks pass. Native Player/probe ELF audit rejects
an interpreter, dynamic dependencies, TLS or unresolved relocated symbols
before applying Scarlet OSABI 83.

This QEMU build left both WAV length fields at zero after exit 0. The raw
`audio-output.wav` is preserved unchanged. The checker creates
`audio-output-finalized.wav`, changes only the RIFF/data length fields, and
verifies identical PCM hashes. Samples are never generated, trimmed or
resampled. The earlier two runs that failed WAV-header analysis remain FAIL;
their guest execution had passed. Final runs use the corrected capture checker.

## Results and limits

The tested static native Player SHA-256 is
`db5fca9606f885c593870e10acf45dec552645863f60469fac01cd79ca13b6eb`. The SGFX audio/game/save/restart/load run
passes in 205.172 seconds; CPU audio/game/window/input regression passes in
74.633 seconds, both with the same binary. The SGFX device recording contains
188.106 seconds of stereo PCM, 10,229,319 nonzero samples, peak 8,009 and zero
clipped samples. These measurements establish virtual-device output, not a
physical listening or fidelity claim. Both save parses report map=3, x=12,
y=6, actors=1, steps=4. The final source includes the successful C `atexit`
reverse-order check and the corrected WAV-header analysis.

Exact successful run results and hashes are saved in
`evidence/native-audio-progress.json` and the private source repository's
`verification/latest.json`. WAV recordings, screenshots, game assets and
game-containing VM images stay local and are excluded from GitHub.

MIDI uses FM synthesis and does not reproduce the Windows GM sound bank.
OGG, Opus, MOD and external SF2/GUS synthesizers are not enabled. Physical
speaker listening, real hardware latency, audio fidelity and stress testing
are unverified. SGFX scaling/presentation and the standard ScarletUI window
remain in place; the game renderer and audio mixer run on the CPU. Player
process restart does not establish save persistence through an OS reboot.
Source-only toolchain/cache reconstruction on a clean machine remains unverified.
