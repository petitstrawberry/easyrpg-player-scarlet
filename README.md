# EasyRPG Player / Scarlet native

EasyRPG Player 0.8.1のAArch64 Scarlet native ABIへの試作移植。
元のSDL2/SWS software backendと、ScarletUI標準Window＋SGFXへ接続した
独立UI backendを保存する。ゲーム描画は320×240のCPU pixman、SGFXは
nearest拡大・表示を担当する。音声は既存native SASへ接続し、
WAV・MP3・FM MIDIとWAV効果音を扱う。

ScarletUI backendは標準のタイトルバー・アプリ名・角丸・閉じる／最大化／復元
操作を使用する。F4で全画面とウィンドウを切り替え、F5でウィンドウを2倍／3倍にする。
ゆめにっき0.10による表示・入力・セーブ・Player再起動後の読込を隔離QEMUで検証する。
OS再起動後の永続化と実機GPUの性能は未検証。

コードと差分、依存取得、再実行手順、ライセンスだけを保存する。
ゲーム素材・画像・ゲーム入りVM・実行ファイル・ビルドや認証cacheは含めない。
ゲーム試験のスクリーンショットはローカル／Libraryで共有する。

- [依存取得と再実行](docs/REPRODUCE.md)
- [ScarletUI接続](port/SCARLETUI-NATIVE.md)
- [native音声と検証](port/AUDIO-NATIVE.md)
- [ライセンスと第三者コード](THIRD-PARTY.md)
- [検証結果](verification/latest.json)

上流public repositoryへpush・PRは行わない。
