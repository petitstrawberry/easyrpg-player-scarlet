# Component forks

上流履歴を保った各public forkの`scarlet-native`ブランチ。公開済みcommitを固定する。

| Repository | Upstream base | Port commit |
| --- | --- | --- |
| [petitstrawberry/SDL](https://github.com/petitstrawberry/SDL/tree/scarlet-native) | `5d249570393f7a37e037abf22cd6012a4cc56a71` | `b6d2226da883f565c251f66838336d4d0bf66d1d` |
| [petitstrawberry/Player](https://github.com/petitstrawberry/Player/tree/scarlet-native) | `e68fff4a13a3dd5d40678ae66ee60f85ccb04153` | `a08eb6bd0f0ffd15fa74b88812af16f90dd2b3a3` |
| [petitstrawberry/liblcf](https://github.com/petitstrawberry/liblcf/tree/scarlet-native) | `6854310c3432e553fd4ae672ce861899c80c3bd0` | `61a95e445b55942f65539a59f5e5fda27754f5bc` |
| [petitstrawberry/fmt](https://github.com/petitstrawberry/fmt/tree/scarlet-native) | `40626af88bd7df9a5fb80be7b25ac85b122d6c21` | `c679826fd6ee70da89fe6910f4c11f033b978c41` |

PlayerのSDL2版とScarletUI版は統合済み。`EASYRPG_UI`を読み、同じバイナリから
必要なUIだけを初期化する。どちらも既存SAS音声接続を使う。

ユーザー承認を受け、4つのpublic forkを作成し、上記ブランチへ変更をpushした。
GitHub上のfork親・公開設定・branch commitを確認済み。PRは作成していない。
従来のprivate mainは稼働するpatch版を保持し、この移行は独立した
`refactor/component-forks`ブランチに置く。

必要なScarlet libc/SWS補完は`scarlet-native.patch`、ScarletUI rendererの補完は
既存MIT sourceとして引き続き保持する。SDL2・Player・liblcf・fmtはfork commit取得後に
追加パッチを適用しない。

通常のfetchで公開済みの固定commitを取得できる。ローカルmirrorによる検証に加え、
公開先からの取得でもcommitとtreeが検証済みの変更と一致することを確認する。
完全なnative toolchain/cache再構築は未検証。
