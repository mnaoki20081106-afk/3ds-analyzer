# 3gxプレビュー

ビルドした3gxのメニューを、3DSなしで見て編集するための道具です。
CTRPluginFramework（CTRPF）で作った3gxなら、どのリポジトリのものでも使えます。

1. 3gxを読み込んで実際に動かし、メニューを描かせる
2. 枠・背景・アイコン・文字を切り出して、1つのHTMLにする
3. HTMLの上で、並べ替え・名前変更・移動・追加・削除をする
4. 差分が「Claudeへの指示」になるので、コピーして次の指示に使う

## 使い方

```sh
pip install unicorn numpy
python3 tools/preview/preview.py PLUGIN.3gx --source プラグインのリポジトリ -o preview.html
```

1分半ほどかかります。

| オプション | 意味 |
| --- | --- |
| `--source DIR` | ソースの場所。指示文にファイル名と行番号、リポジトリ名、コミットが入る |
| `--title-id ID` | ゲームのタイトルID（16進数）。3gx側でIDを確認している場合に必要 |
| `--check [N]` | メニューをN回でたらめに編集し、3gxの描画とHTMLの描画を全ピクセル比べる（Node.jsが必要。約30秒追加） |
| `--font FILE` | 自分の3DSから吸い出した `shared_font.bin`。文字の形も実機と同じになる |
| `--open KEY` | メニューを開くキー。既定は `SELECT`。例: `L+DOWN` |
| `--list` | HTMLを作らず、メニューを文字で出すだけ（数秒）。直す前と後を `diff` で比べる |
| `--png FILE` | 最初の画面を画像で保存 |

## Claudeへ（ほかのリポジトリで使うとき）

- 3gxをビルドしたら、上のコマンドでHTMLを作り、アーティファクトとして公開してユーザーに見せる。
  同じ3gxの作り直しは、同じアーティファクトを更新する。
- `--check` を付け、`identical` が全部そろわなければ、違いがあることをユーザーに伝える。
- `--font` を使ったHTMLには任天堂のフォントが入る。公開の場所に置かない。リポジトリにも入れない。
- ユーザーが貼り付ける指示文の「編集元」のコミットと、今のコミットが違うときは、先に差を確認する。

ほかのリポジトリの `CLAUDE.md` に書く例:

```md
3gxをビルドしたら、https://github.com/mnaoki20081106-afk/3ds-analyzer の tools/preview/README.md に従って
プレビューを作り、アーティファクトで見せる。
```

## 実機と違うところ

- 文字の形。3DS本体のフォントは配布できないので、代わりのフォントを使っている。位置の計算は同じだが、
  文字の幅が少し違うことがある。`--font` で直せるはずだが、本物の吸い出しファイルではまだ試していない。
- 日時は2026年1月1日12時、電池は100%、背景のゲーム画面は灰色で固定。
- 設定画面（歯車の中身）、キーボード、Toolsなどは開けない。メニューと説明文だけ。
- ゲームがないので、名前にゲーム中の値を出す項目は、起動直後の表示になる。
- CTRPFの字形の保存方法を改造した3gx（Manaの新しい版など）は、文字を取り出せずエラーになる。

## ファイル

| ファイル | 内容 |
| --- | --- |
| `run3gx.py` | 3gxの読み込みと実行。ARMの命令は Unicorn、システムコールとサービスは必要な分だけ自作 |
| `preview.py` | メニューの構造を読み、画面を部品に切り分けてHTMLにする |
| `render.js` | 部品から画面を組み立てる。HTMLと照合の両方で使う |
| `page.html` | 編集画面 |
| `check.py` `check.js` | 本物の描画との照合 |
| `font.bcfnt.xz` | 代わりのフォント |

## 元にしたもの

- 3gxの配置と起動の手順は、[Azahar](https://github.com/azahar-emu/azahar) の `plugin_3gx.cpp`、`svc.cpp`、`plgldr.cpp` を参考に書き直した。
- `render.js` の文字の描き方は [CTRPluginFramework](https://gitlab.com/thepixellizeross/ctrpluginframework) に合わせた（`LICENSE-CTRPluginFramework.txt`）。
- フォントは Azahar に入っている代替フォント。欠けていた「ん」など17字は
  [Noto Sans JP](https://fonts.google.com/noto/specimen/Noto+Sans+JP)（SIL Open Font License 1.1）から補った。
  L・R・ZL・ZRと左右スティックの記号（U+E050〜E055）は「?」になっていたので、自分で描いた。
