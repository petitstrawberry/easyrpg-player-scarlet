# Build and reproduce

既存Apple Silicon MacのScarlet toolchain／Nix shellを使う。システム設定は変更しない。
clang/LLD 21.1.8、native Rust `a5a166ab0ba10eaad36eb90d1e4af26eadfdec0c`、
Scarlet QEMU 11.1.0、Python 3.12以上（検証時3.13.13）、CMake/Ninja/Mesonを必要とする。
host toolsのPATHは既存のScarlet開発shellを利用する。元のnative crate cacheとprojectの説明は
[ScarletUI接続の手順](../port/SCARLETUI-NATIVE.md)を参照する。

`env.local.sh`には既存toolchainとprojectの場所を指定する（gitignore、認証情報は書かない）。

```sh
export SCARLET_RUST_TOOLCHAIN=/existing/scarlet-rust-toolchain
export SCARLET_PROBE_CC=/existing/llvm-21/bin/clang
export EASYRPG_LLVM_SOURCE=/existing/rust-scarlet/src/llvm-project
export EASYRPG_EXISTING_PROJECT=/existing/Scarlet/projects/aarch64-limine-full
```

公開済みforkから引数なしで取得できる。オフライン検証ではlocal mirrorを指定できる。
固定commitは`sources.lock.json`。Playerは1つのsource取得で両UIを扱う。

```sh
python3 fetch-sources.py
# オフライン検証用:
# python3 fetch-sources.py --local-git-root /local/forks
# LLVMがない場合だけ --with-llvm を追加する。
bash -c 'source env.sh; cargo fetch --manifest-path Scarlet/user/lib/scarlet-libc/Cargo.toml --target aarch64-unknown-scarlet'
bash -c 'source env.sh; cargo fetch --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml --target aarch64-unknown-scarlet'
bash port/build-player.sh
# sysrootが既にある場合はこれだけ:
bash port/build-audio-deps.sh
bash port/build-player-unified.sh
```

出力は`evidence/native-player-unified/easyrpg-player`とnative音声probe。
既存ScarletUI/SGFX native rlibを読み取り利用し、SAS std adapterとbridgeをworkspace内でビルドする。
完全なclean machineでのtoolchain/cache再構築は未検証。

```sh
mkdir -p evidence
cp "$EASYRPG_EXISTING_PROJECT/bsp/target/aarch64-unknown-none-elf/release/scarlet" evidence/guest-sws-kernel
EASYRPG_YUME_SOURCE=/local/authorized/game EASYRPG_YUME_MODE_TEST=1 \
EASYRPG_YUME_AUDIO_TEST=1 EASYRPG_YUME_SAVE_TEST=1 \
EASYRPG_YUME_OUTPUT=evidence/qemu-unified-sgfx-rerun bash port/reproduce-yume-ui.sh
EASYRPG_YUME_SOURCE=/local/authorized/game EASYRPG_TEST_UI=sdl2 \
EASYRPG_YUME_MODE_TEST=1 EASYRPG_YUME_AUDIO_TEST=1 EASYRPG_YUME_SAVE_TEST=1 \
EASYRPG_YUME_OUTPUT=evidence/qemu-unified-sdl2-rerun bash port/reproduce-yume-ui.sh
EASYRPG_YUME_SOURCE=/local/authorized/game EASYRPG_UI_BACKEND=cpu \
EASYRPG_YUME_AUDIO_TEST=1 EASYRPG_YUME_OUTPUT=evidence/qemu-unified-cpu-rerun bash port/reproduce-yume-ui.sh
```

`EASYRPG_TEST_UI`は試験ゲストの`EASYRPG_UI`、`EASYRPG_YUME_AUDIO_TEST=1`は
`EASYRPG_AUDIO=sas`へ対応する。音声試験を外すとゲストは`EASYRPG_AUDIO=off`で起動する。
SAS native binaryは既存projectのcache `319e2609f5c16fad`から読み取りコピーする。
別の場所なら`EASYRPG_SAS_BINARY`を指定する。ゲーム・録音・VM imageはローカルのみ。
毎回新しいoutputを指定し、試験のセットアップは共有fixture buildを使うため順番に実行する。

UI/音声の未知値拒否、タイトル・入力・メニュー、WAV/MP3/FM MIDI/SE出力を確認する。
SGFXは全画面／角丸／タイトルバー操作、Save01／Player終了／新process／Continue読込も確認する。
SWS software SDL2モードはCPU表示を使う。1vCPU／2GiBの隔離HVF VM、networkとhost shareなし。
当該process groupだけを終了し、他のVMやMacの音声設定は変更しない。

QEMUがWAVの長さ欄を0で残す場合、rawは保存し、別のWAVで長さ欄のみ補正する。
PCM SHA256の一致を確認する。セーブ試験はPlayerの再起動でありOS電源断後の永続化ではない。
