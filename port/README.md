# EasyRPG → Scarlet Native 試作

最小EasyRPG Player 0.8.1をAArch64 Scarlet native ABIへ移植した。隔離QEMUで、公式無料版ゆめにっき0.10のタイトル、現実の部屋での移動、机でのセーブ、Player再起動後のロード、正常終了を確認した。Linux互換環境やhost libc/SDLは使用していない。詳細・制限は[現在の到達点](NATIVE-PROGRESS.md)。

```sh
bash port/reproduce-player.sh
# 再ビルドが不要なら:
bash port/reproduce-player.sh --existing-build
```

成果物は`evidence/native-player/easyrpg-player`。画面は`evidence/qemu-player/native-player-browser.png`と`native-player-about.png`、判定は`display-result.json`、native ELF監査と入力hashは`evidence/native-player/`。

最小構成はSDL2 2.32.10のnative SWS software driver、C/POSIX localeとstreams/pthreadを有効にしたlibc++、liblcf・GNU libiconv・inih・zlib・PNG・scalar pixman・fmt。libiconvでCP932を変換する。audio/ICU/FreeType/HarfBuzz/Lhasa/JSONはOFF。wide runtimeがないためManiacs Unicode regexは明示警告する。

ゲーム検証の再実行（既存ビルドを使用、出力は毎回新しいディレクトリを指定）:

```sh
EASYRPG_GAME_OUTPUT="$PWD/evidence/qemu-game-rerun" bash port/reproduce-game.sh
EASYRPG_YUME_SAVE_TEST=1 EASYRPG_YUME_OUTPUT="$PWD/evidence/qemu-yume-rerun" bash port/reproduce-yume.sh
```

前者はMITの自作fixture。タイトル→(5,5)→(7,5)→Save01→Player終了→再起動→ロード→(8,5)→Save02を、実画面・キー入力・native liblcfで確認する。後者はworkspace内の公式配布ゆめにっき0.10を使用する。`EASYRPG_YUME_SOURCE`で別の取得済みゲームフォルダを指定できる。公式サイトからVectorへの配布経路、取得URL/SHA256、CP932での展開方法は`games/yumenikki-source/SOURCE.json`。ゲーム素材とゲーム入りVMイメージは公開しない。Macのファイル名はinitramfs内だけNFCへ正規化し、元データを変更しない。

確認済み結果は`evidence/qemu-game-verified/display-result.json`（63.693秒）、`evidence/qemu-yume-verified/display-result.json`（101.360秒）。PNG、時刻・SHA256、QMP入力、serial、起動コマンドを同ディレクトリへ保存。再起動は同一VM内のPlayerプロセス再起動で、OSの電源断後の永続化は未検証。

既存toolchain/LLVM sourceとビルド済みScarlet kernel/SWS/bootstrapを読み取りで使用する。`env.sh`を用い、build/install/Cargo cacheとQEMU用diskはこのworkspace内へ隔離。元の編集、別workspace、システム設定は変更しない。push/PRなし。

補助検証:

```sh
bash port/reproduce-cxx.sh              # native C++/locale/iostream/threads/finalizers
bash port/reproduce-sws.sh              # software SDLの画面・mouse/key・resize/fullscreen
bash port/build-sdl2.sh
bash port/reproduce-gpu.sh              # 以前のVulkan/SGFX画像接続試作
```

[SDL2の実装と以前のGPU検証](SDL2-NATIVE.md)を参照。GPU画像接続のPASS_NATIVE_ONLYは標準native Vulkan WSIやSDL GPU2D rendererの完成を意味しない。今回のPlayerは検証済みsoftware経路を使う。

初期C++/dummy依存プローブも`evidence/qemu-native-deps-final/`と`evidence/qemu-reproduced/`に保持している。native archiveのGNU-retain由来OSABI=3を元build_c_startup.pyが拒否するため、明示native final linkを監査してからELF byte 7だけを83にする処理を試作側で行う。Linux ELFのABI変換には使用しない。
