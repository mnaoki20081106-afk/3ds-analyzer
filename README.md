# 3ds-analyzer

自分用の 3DS 解析プラグイン「Nova Plugin」と、その作成ツールです。

- **入手**: [Releases](https://github.com/mnaoki20081106-afk/3ds-analyzer/releases/latest) の `NovaPlugin.3gx`(プラグイン)と `JPDict.bin`(漢字変換の辞書)
- **更新**: プラグインの「その他のツール > アップデート」から。このリポジトリの最新の Release を見ます。

## 元のプラグイン
[Yota-Plugin.3gx](https://github.com/Yota1430/Yota-Plugin.3gx) v2.7.0(作者: Yota1430)の `YotaPlugin-Nocheat.3gx` を改造した、非公式の版です。
辞書も同じ配布元のものです。この版の不具合を、元の作者に問い合わせないでください。

## tools
| ファイル | 内容 |
|---|---|
| `patch_yota.py` | 元の v2.7.0 の 3gx に変更を加えて、`NovaPlugin.3gx` を作る |
| `release.sh` | 作って、このリポジトリの Release として公開する |
| `decompile.sh` ほか | 3gx を ELF に変換し、Ghidra で C と逆アセンブルに書き出す |

新しい版を出すときは、`release.sh` の番号(v2.**8**.0 の 8)を前より大きくします。
