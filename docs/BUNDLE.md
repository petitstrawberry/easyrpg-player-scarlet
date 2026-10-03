# cargo-scarlet bundle

repo直下の`bundle.toml`をScarlet projectのimage layerへ追加する。
SDK 1.0のbundle/script layerを利用し、AArch64版を`/bin/easyrpg-player`へ組み込む。
ゲームデータは含めず、project側でSWS/SGFXとSASを用意する。自動起動やserviceの変更はしない。
現在のPlayer/C++ ABIはAArch64専用で、他architectureのbuild scriptは提供しない。

ローカルcheckoutから利用する例（pathはprojectからの相対位置）:

```toml
[[images.rootfs.layers]]
kind = "bundle"
path = "../easyrpg-player-scarlet/bundle.toml"
```

Gitから利用する場合はbundle定義もcommitで固定する。private repoへのGit認証は
利用する環境で事前に用意し、tokenをmanifestやrepoへ書かない。

```toml
[[images.rootfs.layers]]
kind = "bundle"
source = { git = "https://github.com/petitstrawberry/easyrpg-player-scarlet.git", rev = "<bundle対応commitの40桁SHA>" }
```

通常はscript layerが固定forkと依存を取得し、既存の`port/build-player.sh`でビルドする。
作業先は**利用側project**の`.scarlet/cache/easyrpg-player/<recipe hash>/`。
bundleのGit checkout・他project・システムの設定にはbuild出力を書き込まない。
必要なhost toolsとnative Rust/LLVMは[ビルド手順](REPRODUCE.md)を参照する。

既存の開発shellで次の4変数をexportするか、host設定fileを`EASYRPG_BUNDLE_ENV`で指定する。
設定fileはsource buildの子process内でだけ読み込む。認証情報は含めない。

```sh
export SCARLET_RUST_TOOLCHAIN=/existing/scarlet-rust-toolchain
export SCARLET_PROBE_CC=/existing/llvm-21/bin/clang
export EASYRPG_LLVM_SOURCE=/existing/rust-scarlet/src/llvm-project
export EASYRPG_EXISTING_PROJECT=/existing/Scarlet/projects/aarch64-limine-full
# または export EASYRPG_BUNDLE_ENV=/local/easyrpg-build-env.sh
cargo scarlet image --project /path/to/project --release
```

現試作は既存ScarletUI/SGFX native crate cache `774b428ec77818cc`を読み取り利用する。
そのtoolchainとcacheのclean machine再構築は未対応。bundle形式への対応でこの前提は解消しない。

ビルド済みPlayerを組み込む場合:

```sh
EASYRPG_BUNDLE_BINARY=/absolute/path/to/easyrpg-player \
EASYRPG_BUNDLE_SHA256=<optional-expected-sha256> \
cargo scarlet image --project /path/to/project --release
```

`EASYRPG_BUNDLE_SHA256`は任意で、使わない場合は変数を省略する。
どちらの経路もAArch64 static EXEC、Scarlet OSABI 83、entryとsegmentを検査してから配置する。
Linux/macOS binaryやdynamic/TLS ELFは拒否する。Python 3.12以上が必要。

script layerに`output`を指定せず、外部入力が変わったのにSDKがscript出力を再利用することを避ける。
SDKはlayerをstageして出力hashを計算してから、image生成を再利用するか決める。
`--no-build`はkernel buildだけを省略し、bundle scriptは実行する。

実行時は従来どおり`EASYRPG_UI=scarletui|sdl2`、`SCARLET_UI_BACKEND=sgfx|cpu`、
`EASYRPG_AUDIO=sas|off`で選ぶ。音声を使う場合はproject側のSASを起動しておく。
