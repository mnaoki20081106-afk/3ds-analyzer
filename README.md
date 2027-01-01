# 3ds-analyzer

> [!IMPORTANT]
> **Claude へ: 何かを始める前に [.claude/skills/re/SKILL.md](.claude/skills/re/SKILL.md) を読み、その通りに進める。**
>
> 新しい会話で Claude が最初にこれを読んでいなければ、次の 1 行を貼ってください。
> ```
> 3ds-analyzer の .claude/skills/re/SKILL.md を読んでから始めて
> ```


自分用の 3DS 解析プラグイン「Mana Plugin」と、解析の道具、3DS に配信する AR コードの置き場です。

- 入手: [dist](dist) のいちばん新しい版の `Mana.3gx` と、`JPDict.bin`（漢字変換の辞書）。更新はプラグインの「その他のツール > アップデート」から
- 元のプラグイン: [Yota-Plugin.3gx](https://github.com/Yota1430/Yota-Plugin.3gx) v2.7.0（作者: Yota1430）を改造した非公式の版です。この版の不具合を、元の作者に問い合わせないでください
- 小さい日本語の文字と辞書: M+ BITMAP FONTS（森下浩司、自由に利用・改変・再配布できるフォント）の配布元のものです

**ゲームのファイルを、このリポジトリに置かないでください。** コミットして消しても、履歴に残ります。
材料は非公開の [3ds-workspace](https://github.com/mnaoki20081106-afk/3ds-workspace) の Release（タグ = タイトル ID）に置きます。必要なファイルと置き方は、そこの README にあります。

## 解析
どの 3DS ゲームでも使えます。やり方は [.claude/skills/re/SKILL.md](.claude/skills/re/SKILL.md) の 1 枚だけです。

```
材料を 3ds-workspace に置く → 「<ゲーム名> の〇〇を作って」と頼む
   → AR コードが届く → 3DS で「GitHubからARコードを取り込む」→「テスト中」を ON → 結果を伝える
```

| 場所 | 内容 |
|---|---|
| `tools/re/` | 準備・解析・デコンパイル・AR コード（`ar.py`）・ビルド・実行エンジン |
| `template/` | どのゲームでも使う共通部分だけの 3gx。新しいゲームの 3gx はここから `tools/re/new3gx.py` で作る。Snackworld.3gx から切り出した物で、ライセンスは中の `THIRD_PARTY_*` |
| `cheats/` | 3DS に配信する AR コード。`src/` はアセンブラのソース |
| `games/<タイトル ID>/` | ゲームごとの決まり（`game.json`）と、実機で通った場所、通らなかった場所の記録（`labels.csv`） |
| `tools/re/wheels/` | [unicorn](https://github.com/unicorn-engine/unicorn) 2.1.4（GPL-2.0）と [capstone](https://github.com/capstone-engine/capstone) 5.0.9（BSD）。PyPI の配布物のまま |
| `tools/preview/` | メニューのプレビュー（アーティファクト）を作る |
| `tools/patch_yota.py` `tools/publish.py` `tools/flick/` | Mana.3gx を作る、配信する |

解析だけなら、`dist/` を取らない軽い clone で足ります（99MB → 36MB。`ar.py push` も使えます）: `git clone --filter=blob:none --sparse https://github.com/mnaoki20081106-afk/3ds-analyzer && git -C 3ds-analyzer sparse-checkout set .claude cheats games tools`

## ARコードの配信
`cheats/<タイトル ID>.txt` を既定のブランチにプッシュすると、プラグインの「GitHubからARコードを取り込む」で取り込めます。
今のコードはバックアップされ、ファイルごと入れ替わります(追加ではありません)。

- ファイル名は 16 桁の大文字の 16 進数です。例: `cheats/0004000000055D00.txt`
- UTF-8、256KB まで。`tools/re/ar.py` が作り、確かめて、配信します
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

## Mana.3gx を配信する手順
1. `patch_yota.py` に変更を加える
2. `python3 tools/publish.py 元の.3gx 18 "変更の説明"` を実行する(18 は v2.**18**.0 の番号。前より大きくする)
3. `dist/` もまとめてコミットし、既定のブランチにプッシュする(反映まで 5 分ほどかかることがあります)

元の 3gx は <https://github.com/Yota1430/Yota-Plugin.3gx/releases/download/v2.7.0/YotaPlugin-Nocheat.3gx> です。
`patch_yota.py` は SHA-256 を確かめるので、ほかの版には使えません。

`dist/` のファイルの場所と、既定のブランチの `dist/latest` は、3DS のプラグインが直接読みます。動かしたり消したりしないでください。
