# EasyRPG / Scarlet native 試作の到達点

2026-10-02、このMac上の隔離workspaceで最小EasyRPG Player 0.8.1をビルドし、AArch64 Scarlet native ABIでQEMU起動・入力・終了まで確認した。既存Scarlet/SDK/rust-scarlet/SGFX checkoutや別workspaceは編集していない。public push/PR、システム設定・パッケージの変更なし。後続の依頼でソースのprivate保存が許可された。

## 今回確認したもの

- C/POSIX locale、thread-local uselocale、libc++ localization/iostream/fstream/pthread、printf/scanf、AArch64 setjmp/longjmp、C++ static guard/finalizerを補完。
- `evidence/qemu-cxx-corrected/result.json`: native C++のstring/vector/sort/chrono、binary128 strtoldとprintf、iostreamの数値・ファイル読み書き、C localeのスレッド分離、競合するlocal static初期化、終了時デストラクタをguest exit 0で確認。例外なしruntimeではuncaught_exceptions()を0にする隔離LLVM overlayを使用。
- liblcf 0.8.1、inih r62、zlib 1.3.1、libpng 1.6.47、pixman 0.44.2（scalar）、fmt 11.2.0をnative static libraryとしてworkspace sysrootへインストール。依存の固定revisionは`deps/SOURCES.json`。
- Player本体の全ソースをビルド。native mainのC linkage、0755ディレクトリ作成、SWSの能力に合わせたkeyboard/mouse設定を追加。Wine/OS file dialog/game controllerは無効。
- `evidence/qemu-player/display-result.json`: `--version`終了0、1280×800の実SWS画面、ゲームブラウザ→Aboutのキー操作による画素変化、EscapeでPlayer終了0。PNGとQMP操作・serial・boot commandを同ディレクトリに保存。
- `evidence/native-player/easyrpg-player`: static native ELF、OSABI=83、interpreter/NEEDED/ELF TLS/未解決relocationなし。明示native CRT/依存のリンクを監査してからbyte 7だけをScarlet dispatchへ設定。元build_c_startup.pyのarchive gateはGNU-retain由来のOSABI=3を拒否するまま。
- `evidence/headers-current.log`: 172件のAArch64/RV64 C11/C++11 header検査PASS。実行とsetjmpライブラリのビルド検証はAArch64のみ。

## 最小起動の範囲と残件

今回のPASSはPlayerのCLI・ブラウザに加え、自作ゲームと公式無料版ゆめにっき0.10の実データによるタイトル・マップ・セーブ・Playerプロセス再起動・ロード・正常終了まで。

- liblcf ICU/XMLはOFF。GNU libiconv 1.18をnative staticへビルドし、liblcfのScarlet限定オプションでCP932を接続。ゲストで「ゆめにっき」のCP932→UTF-8→CP932の往復と実ゲームDB/日本語画像名の読み込みを確認。他の非1252/932コードページは今回対象外。
- libc++は例外/RTTI/wide charactersなし。ManiacsのUnicode regex matching/replacementはnative試作で明示警告し、変更を行わない。通常RPG Maker 2000/2003のブラウザ起動に必要なwide runtimeは追加していない。fmtのwide専用instantiationをguardする小さなpatchを適用。
- 音声、FreeType/HarfBuzz、Lhasa/JSON、native OS file dialog、controller/touchは無効。GPU2D renderer/標準native Vulkan WSIは未実装。
- C localeはC/POSIXのみ。その他のlocaleはENOENT。ISO週strftime、filesystem容量statvfs、dirfd-relative unlinkat、permission変更等には未対応が残り、ENOTSUP/ENOSYSを返す。完全なPOSIX libc/SDKとしては扱わない。
- kernel/SWS/bootstrap/CRTは既存ビルドを読み取りで利用。独立したkernel/SWSフルビルド、RISC-V実行は未検証。

`evidence/qemu-game-verified/display-result.json`はPASS。MITの自作fixtureで実メニューのSave01/02をnative liblcfが解析し、map=1、座標(7,5)/(8,5)、party=[1]を確認。`evidence/qemu-yume-verified/display-result.json`もPASS。公式ゆめにっき0.10の説明画面→現実の部屋→移動/メニュー→机でSave01→Player終了0→新Player→Continue/ロード→終了0を確認。セーブ内容はmap=3、(12,6)、party 1人を二度解析した。ロード後に座った主人公への左キーは方向変化のみを観察し、移動距離の検証には含めていない。OS再起動後の永続化、全マップ・イベント・戦闘・音声・GPUの互換性は未検証。

ゲーム検証で、既存libcの`readdir`がディレクトリ不可のstatus APIを使っていた問題を、既存Rust stdと同じnative StreamReadへ修正。初期CPIOのregular fileがstatus seekではESPIPEとなるため、regular fileだけ旧native FileSeekへフォールバックし、PNGのsignature読み直しを確認した。pipe/dir/負の位置は許可しない。`src/stat.rs`のsizeをcrate内で参照可能にした。kernelは変更していない。今回のruntimeでC++プローブも再実行PASS（`qemu-cxx-game-runtime`、5.469秒）。

QMPの短い入力が反映されない場合があるため、自作fixtureは画面上のカーソルと主人公座標を確認して次の入力へ進む。失敗した自動操作、fixtureのSystem画像不足、旧seek経路の失敗は別のevidenceディレクトリに保持し、成功に数えない。

表示接続は、後続の独立試作`Player-scarlet-ui`でScarletUI/SGFXへ接続し、320×240のゲーム画面の拡大と全画面表示を確認した。下記の追加結果と`port/SCARLETUI-NATIVE.md`を参照。音声のnative audio driverとdecoder依存は別の残件。

## 再実行

```sh
bash port/reproduce-player.sh                    # 依存からPlayerまでbuild、監査、隔離QEMU検証
bash port/reproduce-player.sh --existing-build   # 現在のビルドを監査し、QEMUのみ再実行
bash port/reproduce-cxx.sh                       # runtime単体のbuildとguest検証
```

既存Nix toolchain、LLVM source、元Scarlet projectのcache/init/SWSが必要。`env.sh`の固定PATHは既存環境を参照し、direnv hook・システム設定は変更しない。すべてのbuild/install/Cargo cache、guest disk/QMP socketはworkspaceまたは専用一時ディレクトリ内。終了時に停止するのは新規作成したQEMU process groupだけ。

`evidence/patches/`にScarlet・SDL2・Player・fmtの差分（reverse apply check）、`sysroot/lib/`にnative libraries、`evidence/native-player/`にELF監査・native input hashを保存。ScarletのCargo path依存はこのworkspaceの`deps/libm`を前提とするため、差分だけを元Scarletへ適用しても独立SDKにはならない。

## 以前のGPU接続結果

前回の`SDL_scarlet.h` Vulkan/SGFX共有画像接続は`evidence/qemu-gpu-final/display-result.json`がPASS_NATIVE_ONLY（3 frame/2 release、GPU readback、SWS退役後破棄）。Cocoa GL QMP captureはno surfaceで、GPU画面pixel検証は未完了。今回その機能を拡大・再検証していない。前回のnative GPU/SDL probeとprovenanceは保持し、今回の新しいruntimeで再検証した結果と混同しない。

## ScarletUI / SGFX表示の追加結果

`Player-scarlet-ui`の独立ブランチ`prototype/scarlet-ui`にnative BaseUi adapterを追加し、既存ScarletUIのplatform/paint backend、native SWS、SGFXを再利用した。固定済みScarletUIのrendererだけに拡大描画の小さなoverlayを加え、元ScarletUI checkoutは編集していない。ゲーム本体の320×240 pixman描画はCPUのまま、SGFXがnearest拡大と余白描画を担当する。1280×800のScarlet画面で縦横比を維持して全画面表示し、F4で2倍ウィンドウと切替できる。

`evidence/qemu-yume-ui-final/display-result.json`はPASS（177.002秒）。公式ゆめにっき0.10の実画面の拡大・中央配置を画素で確認し、移動・メニュー・Save01・Player再起動・Continue/ロード・終了0まで検証。native liblcfでmap=3、(12,6)、party 1人、steps=4を二度確認した。`qemu-yume-ui-cpu-exit`も同じnative binaryでPASS（54.708秒）、ソフトウェア経路の全画面切替・部屋の移動・メニュー・終了を確認した。

差分は`evidence/patches/player-scarlet-ui.patch`と`scarlet-ui-scaled-buffer.patch`、実入力とcaptureのhashは`evidence/native-ui-progress.json`、再実行手順は`port/SCARLETUI-NATIVE.md`。実ゲーム画面`evidence/native-player-ui/yumenikki-scarletui-fullscreen.png`をLibrary `libfile_9911de2cfe808191812897bbdde8cb77`へ保存した。この画像は終了shortcut修正前の成功したSGFX runのもので、出所とbinary hashを`evidence/library-yume-ui.json`に記録した。

この時点の音声・ScarletUI標準widgetの枠・title更新は未対応だった。後続の標準Window統合結果を下記に記録した。QEMUの仮想GPUだけを試したため、実機GPUの負荷改善とOS再起動後のセーブ永続化は未検証。既存ソフトウェアSDL Playerのbinaryは保持し、publicへのpush/PRとシステム設定変更は行っていない。

## 標準Window・タイトル・角丸の統合

既存ScarletUIの`Window<Spacer>`を利用し、標準タイトルバー・閉じる／最大化／復元のイベントをSWSへ接続した。アプリ名を含む`ゆめにっき - EasyRPG Player`を既存M PLUSフォントで表示し、標準半径10の角丸、非opaqueなSWSサーフェス、透明clear、rounded clipを使う。2倍のゲーム領域640×480に枠を加えた642×513のwindowで、全画面時は枠と角丸を隠す。

同じnative binary `1bca262b30670f3b52bb42c99a58f0fdf3e48e3169ffdb57843d6f5f9caa1403`で、`qemu-yume-ui-corner-order`（SGFX、191.781秒）と`qemu-yume-ui-corner-order-cpu`（60.810秒）がPASS。四隅のdesktop色とtitle glyphに加え、円弧の形と下側の枠線の連続性を実画素で確認し、標準ボタンの最大化／復元、F4全画面切替を検証した。SGFXではセーブ・Player再起動・読込と標準閉じるボタンによる終了0まで確認した。最小化・titlebar dragは接続済みだが自動検証対象外。

旧`qemu-yume-ui-rounded-final`／`rounded-cpu`ではゲーム画像が枠線の後に描かれ、下側の曲線を上書きしていた。四隅が透明なだけでは見逃していたため検査を補強し、旧画面が両経路でFAILすることも記録した（`evidence/corner-regression-before.json`）。bridgeを既存ScarletUIと同じ背景→clip→子要素とゲーム→枠線→clip解除の順に修正した。SGFX geometryと元ScarletUI checkoutは変更していない。

詳細とhashは`evidence/native-ui-integration-progress.json`、再実行は`port/SCARLETUI-NATIVE.md`。以前の枠なしnative UI binaryは`native-player-ui-before-chrome`に保持した。ソース・patch・固定依存取得・ライセンスだけを`private-src/easyrpg-scarlet-native`に整理した。ゲーム素材・スクリーンショット・VM・binary・認証／ビルドcacheはその保存先に含めない。新規public push/PRとシステム変更は行わない。
