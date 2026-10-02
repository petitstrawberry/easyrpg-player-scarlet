# Scarlet Native SDL2

SDL2 2.32.10へ`scarlet`映像バックエンドを追加した。Scarlet native CRT・Rust std-backed libc・native SWS clientを使う静的構成。ホストSDL/musl/Linux ABIは使用しない。成果物はworkspace内の`sysroot/lib/libSDL2.a`、`libsws_client_c.a`、`libscarlet_c.a`、LLVMの浮動小数点parserをnative ABIへ接続した`libscarlet_float.a`と`sysroot/include/SDL2/`。

## ビルドと実行

```sh
bash port/build-sdl2.sh       # nativeライブラリとヘッダをsysrootへ配置
bash port/reproduce-sws.sh   # 再ビルド、ゲスト作成、画面・入力の統合検証
```

Macの既存Nix toolchainを`env.sh`で参照する。すべてのbuild/install先はこのworkspace内。SWS統合検証は既存プロジェクトのビルド済みkernel、bootstrap init、scarlet-ld、SWS、Limine cacheを**読み取りコピー**して使う。`EASYRPG_EXISTING_PROJECT`で参照プロジェクト、`EASYRPG_QEMU_OUTPUT`で検証出力を指定できる。kernel/SWSの独立再ビルドは行っていない。

通常はSWSが`/tmp/sws.sock`で動いていれば既定ドライバが`scarlet`になる。明示する場合は`SDL_SetHint(SDL_HINT_VIDEODRIVER, "scarlet")`を`SDL_Init`前に呼ぶ。SWSがないheadless試験では`dummy`を明示する。C/C++最小例は`native-sws-probe.cpp`、nativeリンク・OSABI監査は`build-probe.py --sws`。C++標準ライブラリを使わずC++17でコンパイルしている。

リンク入力はScarlet CRT、SDL2、SWS staticlib、native float archive、native libc。`pkg-config`の`sdl2.pc`にもSWS archiveを含めた。ただしこの試作のCMake/pkg-config設定は現在のworkspaceへ絶対パスで結び付いており、配布用SDKにはまだ整理していない。最終ELFのScarlet OSABIマークと監査が必要で、汎用LLDの出力をそのまま起動しない。詳細は`README.md`のOSABI説明を参照。

## 実装・検証範囲

最終再現試験は`evidence/qemu-sdl-current/display-input-result.json`でPASS。`guest-checks.txt`にresize/fullscreen/lifecycle、Aキー押下・解放、mouse motion/click、ゲスト終了0を記録。実画面は`native-sdl.png`、native ELF監査は`evidence/native-sws/elf-audit.json`、成果物SHA256は`evidence/sdl-native/provenance.json`。適用可能な差分は`evidence/patches/{sdl2,scarlet}-native.patch`。初期のfixture起動・PCI入力・ハーネス再実行の失敗は別ディレクトリへ残し、成功として扱わない。

- ウィンドウ作成・破棄、title、hide/show/raise、resize、fullscreen。SWSのconfigureに合わせてnative共有メモリを再マップし、SDLへresizeイベントを送る。hideはSWSのminimize、showはrestoreへ対応させている。
- ARGB8888（little-endianではBGRA）ソフトウェア描画。SDL所有フレームをC APIでSWS共有バッファへコピーしてcommit。サイズ・pitch・bytesと整数overflowを確認し、不正なframeは読み取らない。更新は全画面コピーで、部分rect最適化は未実施。
- native pthread、timer、mutex/condition、generic semaphore。前段のdummy構成試験でthread戻り値、stack丸め、再帰mutex、timer callback→semaphore waitも確認済み。
- SWS focus/close/configureイベント、evdev形式のキー、button、absolute/relative motion、wheelをSDLイベントへ変換。absolute X/YはSYN_REPORTでまとめる。pointer lockをrelative mode/grabへ接続した。

QEMU統合検証では、実SWSウィンドウへ赤・緑・青の矩形を描き、各12800画素が実際のQEMUスクリーンに出たことをP6画像から確認する。352×256へのresize、fullscreen→windowedの往復、title・hide/show、2つ目のウィンドウ作成・描画・破棄も実行する。QMPからVirtIO MMIO keyboard/tabletへAキー押下・解放、ポインタ移動・左クリックを投入し、ゲストSDLが受け取った時だけ成功とする。API不正サイズ/stride/overflowの拒否もゲストで確認する。wheel、pointer lock、maximizeは今回の入力統合試験の対象外。

QEMUは新規boot image/UEFI vars、HVF、1CPU、2GiB、ネットワーク・ホスト共有なし。QMP socketとプロセスグループは検証専用で、他VMへ接続しない。最小fixtureにはstemdを入れないため、SWSのready通知retryが終わってからSDLを起動する。成功マーカー後にハーネスがQEMUを終了し、ゲストのC++終了0は別途Rust initが検証する。

## 残る範囲

音声、OpenGL、標準Vulkan surface/swapchain、SDL 2D GPU renderer、gamepad、IME/text input、clipboard、独自cursor、window位置指定は未対応。通常のSDL_Rendererはソフトウェア描画。次節の共有GPU画像APIは別の実験用経路で、EasyRPGのSDL_RenderCopyを高速化する実装ではない。

EasyRPG本体とnative依存は現在ビルド済み。公式ゆめにっき0.10の起動・現実の部屋での移動・机のセーブ・Player再起動後のロードはsoftware経路で確認した。詳細は[現在の到達点](NATIVE-PROGRESS.md)。

提供された`petitstrawberry/sdl2-sws`も隔離コピーで確認した（`deps/sdl2-sws-reference`、`2cf8d14bcd3edca14848c0e79a8d9c36b7a0a099`）。そのdriverはLinux AArch64、通常のlibvulkan.so.1/ICD、VK_KHR_displayによるVulkan fullscreen window向け。native libc/CRTによる通常software windowを提供する今回の経路とはABI・用途が異なる。SWSのAPIとevdev形式の入力を再利用し、Linux用loader/WSIをnativeへそのまま持ち込んでいない。

## 既存Vulkan/SGFX経路の再利用

ローカル実装を確認すると、`sgfx/crates/vulkan-sgfx`にVulkanフロントエンドとnative `linked_entry()`、`VK_SGFX_scarlet_image`/`vkGetImageScarletHandleSGFX`による画像exportが既にある。Scarletの`user/vulkan-canvas-demo`はこのnative経路を使い、Vulkan描画→SGFX共有画像→ScarletUI/SWSへ表示する。今回のSDL2構成がVulkanを無効にしていることと、OSにVulkan実装が存在することは別の話。

既存のSWS C clientにはGPU imageの`register/commit/poll/destroy`もあり、SDL2のnative GPU表示に再利用できる。GPU完了とSWSのbuffer releaseを確認してから画像を再利用する必要がある。CPUのreadbackや単なる画面コピーをGPU rendererの完成として扱わない。

確認時点のVulkan WSI（surface/swapchain/present）はmacOSとLinux `scarlet-wsi`のcfgが対象で、Scarlet native targetは画像export経路を持つ。Linux ABIのKhronos loader/ICD/KHR_displayの既存実装を、そのままnativeで動くと扱わない。native SDL2で標準`SDL_Vulkan_CreateSurface`を提供するならnative windowに対するWSI接続が追加で必要。

またSDL2 2.32.10の標準`SDL_Renderer`一覧にはVulkan driverがない。`SDL_VULKAN=ON`はアプリ自身がVulkanを呼ぶためのwindow/surface APIで、EasyRPGが使う`SDL_RenderCopy`等の高速化にはVulkanを使う2D render driverの追加が必要。次の実装候補は既存native Vulkan frontendと画像exportを再利用したSDL 2D driverで、矩形/texture描画から始めてSWSのGPU register→commit→releaseへ接続する。

現状のPlayerは320×240のstreaming textureを更新し、SDL software rendererがwindowの大きさへ拡大してSWSへ全面コピーする。最初のGPU接続は、この小さい画面のuploadと一枚のtextured quadによる拡大に絞れる。既存vulkan-sgfx画像exportを使い、出力はwindowのbacking extentに合わせる。SWSは通常GPU画像に同一寸法を要求するため、小さい画像のattachだけでは拡大を移譲できない。

別の既存経路として、SWSのsurface-scene protocolとGPU compositorには小さいSHM sourceをdestination rectへ描画する処理もある。これを使うにはC client側のextension/managed window/buffer lifetime/scene commit接続が必要で、今回その接続は実装していない。CPUでゲーム自体のbitmapを作る部分も残る。現在のPlayerにGPU拡大やCPU負荷改善の結果はなく、fullscreenの負荷測定も未実施。

参照元のSGFX checkoutには別作業の未コミット変更（dynamic backend作業等）があるため、調査のみで変更していない。実装へ進む際は既存のnative demoと整合する固定revisionを隔離コピーで使用する。既存native demoの固定revisionに対応したcache rlibを再利用し、以下の接続試験を実行した。


## 最小GPU画像接続の実装・確認

`SDL_scarlet.h`のAttachGpuImage / PresentGpuImage / WaitGpuRelease / DetachGpuImage / RetireGpuImagesを追加。slots 0/1を同じgenerationで登録し、SWSが次の画像を表示してから前の画像をreleaseする既存契約に合わせて交互に使う。Vulkanのproducer fence完了は呼び出し側が保証する。共有画像はBGRA8、native object handleでありLinux fdではない。登録時にSWS clientがhandleを複製し、所有権は呼び出し側に残る。

pending画像の再提示・detachを拒否し、releaseのwindow/buffer/generation/epoch/serialを照合する。timeoutでpendingを消さない。BACKEND_LOSTは新epochを通知するため、bufferの旧epochと一致させず全slotを無効化する。window resize/backend loss後はwindow再作成が必要。これらの異常系のうち実ゲストで確認したのはCPU compositorの拒否、不正window/handle、pending再提示拒否、release前のtimeout。GPU resize、実際のbackend loss、device lossの注入試験は未実施。

表示中の最後の画像はSWSに保持されるのでdetachできない。`RetireGpuImages`がSWSのWINDOW_DESTROYED（compositorがimportを退役した後の通知）を待ち、成功後にSDL_DestroyWindowとVulkan resourceの破棄を行う。timeout時はresourceを保持したまま再試行する。これはwindowを閉じる操作で、同じwindowをSHMへ切り替えるAPIではない。software復帰には通常のSDL windowを作成する。

```sh
bash port/build-sdl2.sh
bash port/reproduce-gpu.sh
```

`port/vulkan-probe/vulkan_cube.rs`はScarletの既存Vulkan cube moduleの無変更コピー（MIT、Scarlet/LICENSE）。既存cacheのash/vulkan-sgfxとshader SPIR-Vを使い、native Rust mainからSDL C APIを呼ぶ。固定ABIのevent-return trampolineがRust crateとC staticlibで重複するため、workspaceのscarlet-osだけ同一syscall stubをweakにした。元checkout/cacheは変更していない。

`evidence/qemu-gpu-final/display-result.json`は**PASS_NATIVE_ONLY**。native VirGL VulkanのGPU readback（68147 foreground pixels、1216 colors）、3 frameの共有画像commit、2 release、pending再提示拒否、退役確認、通常software windowの作成・描画、guest exit 0を確認した。QMP Cocoa GLのscreendumpは`no surface`となり、GPU経路のhost画面のpixel検証は未確認。QMPエラーを記録し、この経路の画面検証をPASSとはしていない。通常のCPU software経路は別のQMP試験でRGB各12800画素と実入力を確認した。

native ELFはOSABI=83、static、interpreter/NEEDED/ELF TLS/未解決relocationなし。GPU結果はSDL_RendererのGPU driverやEasyRPG Player起動の完成を意味しない。
