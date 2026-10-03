# Third-party sources and licenses

This repository combines separately licensed application and build components.
Each component retains its upstream license and notices. `sources.lock.json` records the exact source revisions and checksums.

| Component | License / saved notice |
| --- | --- |
| EasyRPG Player, native Player/UI changes | GPL-3.0-or-later; `licenses/EasyRPG-Player-GPL-3.0.txt` |
| liblcf and CP932 support | MIT; `licenses/liblcf-MIT.txt` |
| Scarlet, native libc extensions | MIT; `licenses/Scarlet-MIT.txt` |
| ScarletUI platform/renderer and scaled-buffer extension; Rust bridge | MIT; `licenses/ScarletUI-MIT.txt` |
| SDL2 native SWS backend | zlib; `licenses/SDL2-zlib.txt` |
| LLVM libc parser and libc++ runtime | Apache-2.0 WITH LLVM-exception; `licenses/LLVM-Apache-2.0-with-exceptions.txt` |
| GNU libiconv library | LGPL-2.1-or-later; `licenses/libiconv-LGPL-2.1.txt` |
| inih | BSD-3-Clause; `licenses/inih-BSD-3-Clause.txt` |
| fmt | MIT; `licenses/fmt-MIT.txt` |
| zlib | zlib; `licenses/zlib.txt` |
| libpng | libpng licenses; `licenses/libpng.txt` |
| pixman | MIT-style; `licenses/pixman.txt` |
| SpeexDSP 1.2.1 resampler | BSD-3-Clause; `licenses/SpeexDSP-BSD-3-Clause.txt` |
| mpg123 1.33.7 decoder | LGPL-2.1; `licenses/mpg123-LGPL-2.1.txt` |
| Rust libm 0.2.16 | MIT; `licenses/libm-MIT.txt` |
| M PLUS UI font, fetched with Scarlet | SIL OFL 1.1; `licenses/MPLUS-OFL-1.1.txt` |

SGFX and native Rust runtime are external build inputs; their upstream
licenses remain with the pinned upstream sources.

Yume Nikki is separate copyrighted freeware. No game data, game screenshot,
RPG_RT executable, or game-containing image is stored in this repository.
