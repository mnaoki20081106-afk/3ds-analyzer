# 3ds-analyzer

自分用の 3DS 解析プラグイン「Mana Plugin」と、その作成ツール、3DS に配信する AR コードの置き場です。

- [解析の流れ](#解析の流れ) / [リポジトリは2つ](#リポジトリは2つ) / [Release の作り方](#release-の作り方) / [3gx の仕組み](#3gx-の仕組み)
- **入手**: [dist](dist) の、いちばん新しい版のフォルダにある `Mana.3gx`(プラグイン)と、`JPDict.bin`(漢字変換の辞書)
- **更新**: プラグインの「その他のツール > アップデート」から。既定のブランチの `dist/latest` を見ます。

## 元のプラグイン
[Yota-Plugin.3gx](https://github.com/Yota1430/Yota-Plugin.3gx) v2.7.0(作者: Yota1430)の `YotaPlugin-Nocheat.3gx` を改造した、非公式の版です。

WP / BP の設定画面の小さい日本語の文字は、M+ BITMAP FONTS(森下浩司、自由に利用・改変・再配布できるフォント)です。
辞書も同じ配布元のものです。この版の不具合を、元の作者に問い合わせないでください。

## リポジトリは2つ
| | [3ds-analyzer](https://github.com/mnaoki20081106-afk/3ds-analyzer)(ここ) | 3ds-workspace |
|---|---|---|
| 公開 | **公開** | **非公開** |
| 役割 | 3DS に届けるもの | 解析の材料 |
| 中身 | プラグイン(`dist/`)、AR コード(`cheats/`)、ツール(`tools/`) | ゲームごとの Release(`code.bin`、`extheader.bin`、メモリのダンプなど) |
| 理由 | 3DS はログインせずに読むので、非公開にすると更新も取り込みも止まる | ゲームのファイルは著作物なので、公開できない |

**ゲームのファイルを、このリポジトリに置かないでください。** コミットして消しても、履歴に残ります。

## 解析の流れ
```
3DS でファイルを取り出す → 3ds-workspace の Release に保存 → Claude が解析
   → cheats/<タイトル ID>.txt をここにプッシュ → 3DS で取り込む → 結果を伝えて直す
```

1. **材料を用意する**: GodMode9 などで `code.bin` と `extheader.bin` を取り出す。更新データを入れて遊んでいるなら、更新データの分も用意する。
2. **保存する**: 3ds-workspace の、タグがタイトル ID の Release に入れる([作り方](#release-の作り方))。
3. **解凍する**: `code.bin` は圧縮されているので、元に戻す。

   `python3 -I tools/uncompress_code.py code.bin extheader.bin out.bin`

   ゲームの中のアドレスは「`out.bin` の位置 + `0x100000`」。
4. **解析する**: Ghidra で `out.bin` を ARM v6(リトルエンディアン)、開始アドレス `0x100000` として開く。
   動いているときにしか分からない値(所持金の場所など)は、プラグインの Search や Hex Editor で調べて、アドレスとダンプを渡す。
5. **コードを書く**: [AR コードの配信](#arコードの配信)の形で `cheats/<タイトル ID>.txt` を作り、既定のブランチにプッシュする。
   アセンブラのルーチンは `tools/ar/` に置き、`tools/ar/routine.py` で AR コードに変換する(使い方はソースの先頭の行)。
6. **3DS で試す**: ゲーム中に、プラグインのメインメニューの「GitHubからARコードを取り込む」を選ぶ。
7. **直す**: 動いたかどうかを伝えて、5 に戻る。

気を付けること
- **本体と更新データでは、アドレスが変わります。** 遊んでいるほうの `code.bin` を解析します。どの版のコードかを、コードの名前かフォルダ名に書いておきます。
- タイトル ID は、更新データを入れていても、ゲーム本体の `00040000…` です。`0004000E…` は更新データの ID なので、ファイル名やタグには使いません。
- 取り込みは入れ替えです。3DS で作ったコードも残したいときは、先に `cheats/` のファイルに書き足します。

## Release の作り方
3ds-workspace では、**1 つのゲーム = 1 つの Release、タグ = タイトル ID** です。

| ファイル名 | 中身 |
|---|---|
| `code.bin` / `extheader.bin` | ゲーム本体 |
| `exdeta.code.bin` / `exdeta.extheader.bin` | 更新データ(タグはゲーム本体と同じ) |

**ブラウザで作る**: 3ds-workspace の Releases > Draft a new release で、タグにタイトル ID を入れて、ファイルを追加して公開する。

**Claude や Git で作る**: 専用のブランチにプッシュすると、GitHub Actions(`save.yml`)が Release に保存して、ブランチを消します(1 ファイル 100MB まで)。

```sh
cd 3ds-workspace
ID=0004000000055D00                      # ゲーム本体のタイトル ID
git checkout --orphan upload/$ID         # .github/workflows/save.yml は残す
git rm --cached README.md && rm README.md
mkdir files                              # 保存するファイルをここに置く
echo "ゲームの名前" > files/TITLE        # 新しい Release の名前(なくてもよい)
git add files .github && git commit -m "Files for $ID"
git push origin upload/$ID
git checkout main
```

同じ名前のファイルは入れ替わり、ほかのファイルは残ります。タイトル ID は `uncompress_code.py` でも表示されます。

## 3gx の仕組み
3gx は、Luma3DS がゲームと一緒に読み込むプラグインの形式です。ゲームのファイルは書き換えません。

1. Rosalina メニューの Plugin Loader を Enabled にして、ゲームを起動する。
2. Luma3DS が SD カードの `/luma/plugins/<タイトル ID>/` の 3gx を探す。なければ、全ゲーム共通の `/luma/plugins/default.3gx` を使う。
3. チェックサムを確かめて、ゲームのメモリの `0x07000000` に読み込む。
4. プラグインがゲームと同じメモリの中で動く。だから、ゲーム中にメニューを出して、値を読み書きできる。

Mana.3gx の中身

| 場所 | 内容 |
|---|---|
| ヘッダー(`0x000`~) | 名前、各部分の位置と大きさ。`0x34` にチェックサム |
| code / rodata / data(`0x220`~) | プログラムとデータ。ファイルの `0x220` がメモリの `0x07000100` になる |
| 自作コード(data の最後) | `tools/flick` の C コード。元の .bss のすぐ後ろに足してある |
| RomFS(ファイルの最後) | 説明書などのファイル。最後の 16 バイトに、位置と大きさ |

- 元のソースコードはないので、`patch_yota.py` が**完成品の命令を直接書き換えて**作ります。新しい機能は C で書いて `tools/flick` に足し、元のプログラムからそこへ飛ばします。
- `0x34` は code + rodata + data を 4 バイトずつ足した合計です。1 バイトでも変えたら計算し直さないと、「This plugin file is corrupted」と出て起動しません(`patch_yota.py` が最後に計算します)。
- AR コードは、3gx とは別の、ただのテキストです。プラグインが `/cheats/<タイトル ID>.txt` を読んで実行します。**コードを変えるだけなら、プラグインを作り直す必要はありません。**

## ARコードの配信
`cheats/<タイトル ID>.txt` を既定のブランチにプッシュすると、プラグインの「GitHubからARコードを取り込む」で取り込めます。
今のコードはバックアップされ、ファイルごと入れ替わります(追加ではありません)。

- ファイル名は 16 桁の大文字の 16 進数です。例: `cheats/0004000000055D00.txt`
- UTF-8、256KB まで
- プッシュから 1 分ほどで届きます

```
[++フォルダの名前]
[コードの名前]
00301234 0098967F
[--]
[別のコード]
D3000000 00300000
20001234 00000063
D2000000 00000000
```

## tools
| ファイル | 内容 |
|---|---|
| `patch_yota.py` | 元の v2.7.0 の 3gx に変更を加えて、`Mana.3gx` を作る |
| `publish.py` | 新しい版を作って `dist/` に置く。プッシュすると配信される |
| `flick/` | フリック入力・メニューの並べ替え・ARコードの取り込みの C コード。直したら `build.sh` で `flick.bin` を作り直す(clang・lld・llvm が必要) |
| `check_3gx.py` | 3DS のローダーと同じ方法で、ファイルが壊れていないか調べる(`pip install unicorn` が必要) |
| `uncompress_code.py` | ゲームの `code.bin` を解凍して、タイトル ID とアドレスを表示する |
| `decompile.sh` ほか | 3gx を ELF に変換し、Ghidra で C と逆アセンブルに書き出す |

## Claude のスキル
`.claude/skills/` にあり、このリポジトリで始めたセッションが自動で読み込みます。どれも元のまま入れています。

| スキル | 使う場面 | 元 |
|---|---|---|
| `reverse-engineering` | ゲームや 3gx の解析。ファイルの調査、Ghidra での書き出し、版どうしの比較 | [EncidXVII/claude-reverse-engineering-skill](https://github.com/EncidXVII/claude-reverse-engineering-skill) `c80130d`(Apache-2.0) |
| `systematic-debugging` | コードが動かない時。直す前に原因を突き止める | [obra/superpowers](https://github.com/obra/superpowers) `522986d`(MIT) |
| `verification-before-completion` | 「できた」と言う前に、確かめた証拠をそろえる | 同上 |
| `dispatching-parallel-agents` | 独立した作業を、複数のサブエージェントに同時に任せる | 同上 |
| `swarm-planner` | 依存関係つきの計画を作る | [am-will/swarms](https://github.com/am-will/swarms) `1102681`(MIT) |
| `parallel-task` | その計画を、順番を守って並列で実行する | 同上 |
| `super-swarm` | 独立した作業が大量にある時に、一気に並列で実行する | 同上 |
| `orchestration` | 作業の分け方の型を集めたもの | [spences10/claude-code-toolkit](https://github.com/spences10/claude-code-toolkit) `2c9542c`(MIT) |

並列作業の決まりは `CLAUDE.md` にあります。

## 新しい版を配信する手順
1. `patch_yota.py` に変更を加える
2. `python3 tools/publish.py 元の.3gx 18 "変更の説明"` を実行する(18 は v2.**18**.0 の番号。前より大きくする)
3. `dist/` もまとめてコミットし、既定のブランチにプッシュする(反映まで 5 分ほどかかることがあります)

元の 3gx は <https://github.com/Yota1430/Yota-Plugin.3gx/releases/download/v2.7.0/YotaPlugin-Nocheat.3gx> です。
`patch_yota.py` は SHA-256 を確かめるので、ほかの版には使えません。

`dist/` のファイルの場所と、既定のブランチの `dist/latest` は、3DS のプラグインが直接読みます。動かしたり消したりしないでください。
