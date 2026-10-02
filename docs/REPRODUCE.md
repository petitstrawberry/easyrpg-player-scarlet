# 依存取得と再実行

この保存先はソース試作であり、完成したSDKやVM配布ではない。Apple Silicon Macの
既存Scarlet開発環境で検証した。clang/LLD 21.1.8、Scarlet Rust toolchain
`a5a166ab0ba10eaad36eb90d1e4af26eadfdec0c`、Scarlet QEMU 11.1.0、CMake/Ninja/Meson、
Python 3.13、Xcodeのswiftc/screencaptureを使用する。既存のNix shellを使用し、
システム設定やパッケージをこのrepoのために変更しない。
依存取得の`python3`は3.12以上が必要。Mac標準のXcode Python 3.9ではなく、
既存開発環境のPythonを使う（検証時はNix Python 3.13.13）。

```sh
python3 fetch-sources.py
# LLVMを持っていない場合のみ（大きなcheckout）:
python3 fetch-sources.py --with-llvm
```

固定commit／archive SHA256は`sources.lock.json`。取得したsourceはgitignore内へ置き、
original checkoutを変更しない。各patchのforward/reverse applyを確認する。
Scarlet archiveにあるM PLUS UIフォントとOFL noticeは試験ゲストだけへコピーする。

`env.local.sh`に既存環境の値を設定する（gitignore、認証情報は書かない）:

```sh
export SCARLET_RUST_TOOLCHAIN=/existing/scarlet-rust-toolchain
export SCARLET_PROBE_CC=/existing/llvm-21/bin/clang
export EASYRPG_LLVM_SOURCE=/existing/rust-scarlet/src/llvm-project
export EASYRPG_EXISTING_PROJECT=/existing/Scarlet/projects/aarch64-limine-full
# LLVM checkoutを上記で取得した場合は、そのdeps/llvm-projectを指定する。
```

検証時の正確なNix PATHは`docs/env.verified-mac.sh`に保持した。PATH以外に
native CRT／Rust std、kernel・init・scarlet-ld・SWSのビルド済み入力が必要。
音声試験には既存native SASも必要。検証環境では
`.scarlet/cache/target/319e2609f5c16fad/aarch64-unknown-scarlet/release/sas`を読み取り利用する。
別の場所にある場合は`EASYRPG_SAS_BINARY`を指定する。
元projectの`.scarlet/cache/target/774b428ec77818cc`にはScarletUI
`e6e00f11c95de371057899ec05b7a832d04adc7f`のnative rlibが必要で、
`build-player-ui.sh`が期待するcrate名・hashは固定している。別cache／別toolchainで
同じ名前になるとは限らない。完全なsource-only再構築は今回未検証。
既存projectを新規に用意する際はScarletの`cargo scarlet image --release --project
projects/aarch64-limine-full`手順を参照する。実行は大きなビルドなのでこのfetchは
自動で実行しない。既存projectを読み取り入力として使うのが検証済み経路。

Rust/C++のcacheや新規出力はrepo内へ隔離する。Cargoのpublic依存は先に取得する:

```sh
bash -c 'source env.sh; cargo fetch --manifest-path Scarlet/user/lib/scarlet-libc/Cargo.toml --target aarch64-unknown-scarlet'
bash -c 'source env.sh; cargo fetch --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml --target aarch64-unknown-scarlet'
bash port/build-player.sh
bash port/build-audio-deps.sh
bash port/build-player-ui.sh
```

検証済みkernelを`evidence/guest-sws-kernel`へコピーする:

```sh
mkdir -p evidence
cp "$EASYRPG_EXISTING_PROJECT/bsp/target/aarch64-unknown-none-elf/release/scarlet" evidence/guest-sws-kernel
```

正規に取得したゲームフォルダを指定し、毎回新しいoutputを使う:

```sh
EASYRPG_YUME_AUDIO_TEST=1 EASYRPG_YUME_SOURCE=/local/game/folder \
EASYRPG_YUME_OUTPUT=evidence/qemu-yume-ui-rerun EASYRPG_YUME_SAVE_TEST=1 \
  bash port/reproduce-yume-ui.sh
EASYRPG_YUME_SOURCE=/local/game/folder EASYRPG_UI_BACKEND=cpu \
EASYRPG_YUME_OUTPUT=evidence/qemu-yume-ui-cpu-rerun \
  bash port/reproduce-yume-ui.sh
```

GPU captureはQMP CPU surfaceがないため、当該QEMU PIDのMac windowだけを取得する。
既存の画面収録権限が必要。testは当該QEMUをhideしてhost keyboard入力を避ける。
1 vCPU／2 GiB HVF、host share／networkなし。終了時に止めるのはtest自身のprocess group。
ゲーム素材・initramfs・disk・スクリーンショットはgitignore内へ残す。

セーブはVM内の`/tmp/yume-saves`で確認し、二度native liblcf解析する。
確認する再起動はPlayer processであり、OS電源断後の永続化は含まない。

音声試験は`EASYRPG_YUME_AUDIO_TEST=1`で有効にする。既存SASをゲスト内で起動し、
実ゲーム内のWAV／MP3／MIDIとWAV効果音を専用probeで再生した後、Playerを
`--no-audio`なしで起動する。virtio-soundの出力を当該outputの`audio-output.wav`へ
保存し、`audio-result.json`で形式・実サンプル・消費リング・終了状態を確認する。
波形とゲームデータはローカルだけに残す。SASのglobal volumeはこの隔離VMの25%設定を
そのまま使う。Macの音声設定や他のVMには触れない。MIDIはFM音源、OGG/Opus/MODは未対応。
QEMUがWAVの長さ欄を0で残した場合は、raw録音を保存し、長さ欄だけ補正した
`audio-output-finalized.wav`を別に作る。PCMの一致をSHA256で確認する。
