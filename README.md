# 3ds-analyzer

自分用の 3DS 解析プラグイン「Mana Plugin」と、その作成ツールです。

- **入手**: [dist](dist) の、いちばん新しい版のフォルダにある `Mana.3gx`(プラグイン)と、`JPDict.bin`(漢字変換の辞書)
- **更新**: プラグインの「その他のツール > アップデート」から。既定のブランチの `dist/latest` を見ます。

## 元のプラグイン
[Yota-Plugin.3gx](https://github.com/Yota1430/Yota-Plugin.3gx) v2.7.0(作者: Yota1430)の `YotaPlugin-Nocheat.3gx` を改造した、非公式の版です。
辞書も同じ配布元のものです。この版の不具合を、元の作者に問い合わせないでください。

## tools
| ファイル | 内容 |
|---|---|
| `patch_yota.py` | 元の v2.7.0 の 3gx に変更を加えて、`Mana.3gx` を作る |
| `publish.py` | 新しい版を作って `dist/` に置く。プッシュすると配信される |
| `flick/` | フリック入力とメニューの並べ替えの C コード。直したら `build.sh` で `flick.bin` を作り直す(clang・lld・llvm が必要) |
| `check_3gx.py` | 3DS のローダーと同じ方法で、ファイルが壊れていないか調べる(`pip install unicorn` が必要) |
| `decompile.sh` ほか | 3gx を ELF に変換し、Ghidra で C と逆アセンブルに書き出す |

## 新しい版を配信する手順
1. `patch_yota.py` に変更を加える
2. `python3 tools/publish.py 元の.3gx 12 "変更の説明"` を実行する(12 は v2.**12**.0 の番号。前より大きくする)
3. `dist/` もまとめてコミットし、既定のブランチにプッシュする(反映まで 5 分ほどかかることがあります)

元の 3gx は <https://github.com/Yota1430/Yota-Plugin.3gx/releases/download/v2.7.0/YotaPlugin-Nocheat.3gx> です。
`patch_yota.py` は SHA-256 を確かめるので、ほかの版には使えません。

`dist/` のファイルの場所と、既定のブランチの `dist/latest` は、3DS のプラグインが直接読みます。動かしたり消したりしないでください。
