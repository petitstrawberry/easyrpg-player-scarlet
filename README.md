# EasyRPG Player / Scarlet native

EasyRPG Player 0.8.1のAArch64 Scarlet native ABI向け試作。
Playerは1本の`scarlet`ブランチへ統合し、同じ実行ファイルでUIと音声を選ぶ。

```sh
EASYRPG_UI=scarletui SCARLET_UI_BACKEND=sgfx EASYRPG_AUDIO=sas easyrpg-player --project-path /games/yume
EASYRPG_UI=scarletui SCARLET_UI_BACKEND=cpu EASYRPG_AUDIO=sas easyrpg-player --project-path /games/yume
EASYRPG_UI=sdl2 SDL_VIDEODRIVER=scarlet SDL_RENDER_DRIVER=software EASYRPG_AUDIO=sas easyrpg-player --project-path /games/yume
EASYRPG_UI=scarletui EASYRPG_AUDIO=off easyrpg-player --project-path /games/yume
```

UIの既定値はScarletUI、音声はSAS。未知のモードは終了コード2で拒否する。
ScarletUIの標準タイトルバー・角丸、SGFXでのnearest拡大表示、CPU描画の選択を維持する。
SDL2は既存native SWS software backendを使う。音声はどちらも同じGenericAudio＋SASを使う。
ゲーム描画は320×240のCPU pixman。WAV・MP3・FM MIDIとWAV効果音を扱う。

このrepoはbuild/reproduceの入口。SDL2・Player・liblcf・fmtの変更は各forkの
`scarlet`ブランチで管理し、`sources.lock.json`でcommitを固定する。
それらの差分パッチはbuild時に重ねない。ScarletとScarletUIは既存の所有repoを参照し、
未反映の最小補完とrenderer sourceをこの試作に保持する。

4つのforkの`scarlet`ブランチはGitHubへ公開済み。
通常の`fetch-sources.py`で固定commitを取得する。
オフライン検証では`fetch-sources.py --local-git-root /local/forks`も利用できる。

`cargo-scarlet`のprojectから、repo直下の`bundle.toml`をbundle layerとして利用できる。
AArch64 Playerを利用側projectのcacheでビルドして`/bin/easyrpg-player`へ組み込む。
ビルド済みPlayerの指定も可能。[組込手順](docs/BUNDLE.md)を参照する。

- [依存取得・再実行と環境変数](docs/REPRODUCE.md)
- [cargo-scarlet bundleへの組込](docs/BUNDLE.md)
- [forkへの移行と各commit](docs/COMPONENT-FORKS.md)
- [既存ScarletUI接続](port/SCARLETUI-NATIVE.md)
- [native音声](port/AUDIO-NATIVE.md)
- [ライセンス](THIRD-PARTY.md)
- [検証結果](verification/latest.json)

ゲーム素材・録音・画像・ゲーム入りVM・実行ファイル・build/cache・認証情報は含めない。
MIDIはFM音源。実機の音質・遅延・GPU性能と、OS再起動後のセーブ永続化は未検証。
上流へのPRは作成していない。
