# 引き継ぎ（新しい会話はここから）

新しい会話で前の環境をそのまま使うための資料。道具の本体は、非公開の 3ds-workspace の Release `00040000001C1800` にある `toolbox.tar.xz`（ゲームのコードを含むので公開しない）。

## 1. 環境を戻す（約 1 分）

1. `add_repo` で `mnaoki20081106-afk/3ds-workspace` と `mnaoki20081106-afk/Snackworld.3gx` を `push` で付け、クローンする。Snackworld.3gx は 3ds-analyzer と同じ名前のブランチで作業する（無ければ main から）
2. Release から取って復元する

```sh
W=<作業フォルダ（scratchpad）>/sw; mkdir -p $W.dl; cd $W.dl
REPO=repos/mnaoki20081106-afk/3ds-workspace
for n in toolbox.tar.xz restore.sh; do
  id=$(gh api $REPO/releases/tags/00040000001C1800 -q ".assets[]|select(.name==\"$n\").id")
  gh api $REPO/releases/assets/$id -H 'Accept: application/octet-stream' > $n
done
bash restore.sh $W toolbox.tar.xz <Snackworld.3gx のクローン>
```

3. 道具の中のパスは `/tmp/claude-0/s/207063468224/scratchpad`（以下 **S**）と `/home/user/mnaoki20081106-afk/snackworld.3gx`（以下 **R**）で固定。`restore.sh` がそこから本物へリンクを張る
4. S で `export PYTHONPATH=$PWD/pylib; python3 sure_t.py` が「全部OK」なら使える

S の道具は、持ち主に頼まれた時だけ「6. 道具箱を保存する」で保存する。コンテナが消えると S も消える。

## 2. 解析

- 対象は**更新データ**のコード（更新データは常に入っている）。`snack/exdeta.dec.bin`、番地 = 位置 + `0x100000`
- まず資料を引く：R の `docs/SnackWorld_RE_notes.md`（番地とデータの構造）、`docs/BossSnackAI_status.md`、`docs/JaraSnackEditor.md`

`cd $S/snack; export PYTHONPATH=../pylib:.` をしてから：

| やること | コマンド |
|---|---|
| 逆アセンブル | `python3 dis_.py 42c580-42c670 …`（必要な所だけ） |
| 呼び出し元と参照 | `python3 who.py 5d4804 …` |
| 逆コンパイル済みの関数 | `bash f.sh 5d4904`（`all.c` の `// ==== 005d4904` を抜き出す） |
| 値を探す | `python3 -c "from st import *; print(hex(g.w(0x804ca8)), f2(0xac212687))"` |
| スクリプトのイベント名 | 番号は名前の crc32（例 `ShutterChanceLoadExtObj` = `0x7BDCD904`） |

Ghidra（`all.c` にない時だけ。12.2）：

```sh
export PATH=$PATH:/nix/var/nix/profiles/default/bin
G=/nix/store/9qkjmr77xzjb2sd2l1inij0b3k2y5ia8-ghidra-12.2
nix-store --realise $G --option substituters https://cache.nixos.org --option require-sigs true
$G/bin/ghidra-analyzeHeadless <作業用> p -import dec.elf -processor ARM:LE:32:v6 -scriptPath $S/snack/scr -postScript Dump.java out.c
```

- `code.bin` の解凍は `tools/uncompress_code.py`、3gx の逆コンパイルは `tools/decompile.sh`
- ゲームのスクリプト（romfs）は手元に無い。スクリプトが決めることは推測と書く
- CTRPF のソースは `$S/ctrpfsrc/up/Library`

## 3. 実装の決まり（Snackworld.3gx）

- フックは「元の命令 → BL → 中継（`ldr pc,[pc,#-4]` + 番地）→ プラグインの関数」。中継は OFF でも残す。場所は `AllocHookCave` か、`docs` にある空き
- ゲームのスレッドで動く関数で `snprintf` などの libc を使わない。`s0`〜`s15`、`r0`〜`r3`、`r12` は壊れる
- 毎フレームの関数で `Process::Pause()` を呼ばない。`OSD::Notify` は英語だけ
- 項目の名前や並びを変えると、ON・お気に入り・ホットキーが一度消える。用も無く変えない（色変更のフォルダは別で、必ず最後）
- 説明文を変えたら `note9_t.py`（幅で落ちないか）

## 4. ビルドと試験（S で動かす）

| やること | コマンド |
|---|---|
| 開発用ビルド | `bash dev.sh`（約 1 分。`boss.sym` 13 行、`town.sym` 25 行） |
| 1 つの試験 | `export PYTHONPATH=$PWD/pylib; python3 shut_t.py` |
| 全部の試験 | `bash reg.sh` を裏で動かす（45 個、約 3 分）。`reg/SUM` に `DONE 45/45` が出れば終わり |
| 一覧に足す | `reg/list` に 1 行 |

- 試験はゲームの本物のコードを unicorn で動かす。新しい試験は `sure_t.py`（ゲームの関数をつなぐ）、`gaming6_t.py`（画面）をまねる
- 試験の間は `swb/` の 3gx を替えない。プレビューの確認を同時に動かさない
- ビルドは `pablomk7/libctrpf:0.7.4`（`bld.sh` がビルドの間だけ dockerd を動かす）

## 5. 配信（持ち主が「配信して」と言った時だけ）

1. 全部コミットしてから、S で `bash relb.sh 154`（`3gx 0 updater 0`）
2. `bash reg.sh`、終わってから単独でプレビューの確認：
   `python3 pv/tools/preview/preview.py swb/Snackworld.3gx --source $R --title-id 00040000001C1800 --check 44 -o pv/check.html`（全部 identical。約 2 分なので裏で）
3. R で `echo v1.0.154 > VERSION; mkdir ext`、`relNNN/Snackworld.3gx` を直下と `ext/` に、`relNNNu/ext/updater.bin` を `ext/` に置く
4. `python3 tools/publish.py "更新内容"`（7 行、1 行 30 字まで）
5. `git add VERSION dist`、コミット、作業ブランチと `main` に push
6. `https://raw.githubusercontent.com/mnaoki20081106-afk/Snackworld.3gx/HEAD/dist/latest` が新しくなるのを待つ
7. 更新できるか確認：`cd $S/sd; ROOTS=$S/roots.pem ASAN_OPTIONS=detect_leaks=0 timeout 60 ../upd/h v1.0.153 1`（今の 1 つ前の版）、できた `Snackworld.3gx` の sha256 を `dist` と比べる
8. R の `Snackworld.3gx` と `ext/` を消す

### プレビュー

- 作る（単独で）：上の `--check 44` を付けずに `-o pv/preview.html`
- 更新する：アーティファクト `4418eab5-3b64-4720-ae08-097a2e8bf6bd` の `index.html`。`get_artifact` で今の版を見て `base_version` に入れ、`publish_files`。自分だけが見られる
- 持ち主はプレビューで編集した内容を貼って頼んでくる。「コミット xxxx」と今の HEAD のずれを先に見る

## 6. 道具箱を保存する

`toolbox.tar.xz` を作り直し（ビルドの跡 `rel*`、`pylib`、`snack/gh*`、ログは入れない。1 ファイル 100MB まで）、3ds-workspace の `upload/00040000001C1800` ブランチに push する。手順は [README](../README.md#release-の作り方)。手元に同じ名前の古いブランチが残っていると `--orphan` が失敗し、古い中身を push してしまうので、先に確かめる。push の後は Release の `digest` を手元の `sha256sum` と比べる。

## 7. 今の状態（2026-12-28、v1.0.153）

- Snackworld.3gx：v1.0.153 を配信済み。作業ブランチと main は同じ。プレビューのアーティファクトは v1.0.152 のまま（画面は変わっていない）
- Mana.3gx：v2.18.0

実機で確認済み：街ダンジョン化（始まる、敵が出る）、味方にしたボスが技で戦う、アイテム入手、斬撃など

実機の結果待ち（言われるまで始めない）：
- **街ダンジョン化**（v1.0.153）：場所を離れると敵と重なり、引っ張られる不具合。街の配置表が残っていたのが原因とみて、`0x479D38` の引数を 0 に直した。試験 `tbox_t.py` で再現と直りを確認。`reg.sh` はまだ（配信用のビルドで動かす）
- **シャッターチャンス確定**（v1.0.152 で作り直し）：倒した場所に出るか、見た目がおかしくないか。出ない時は、倒した直後の `ShutterChanceLoadExtObj` → `CreateExtObj` が間に合っていない可能性をまず疑う
- **シャッターチャンス即成功**：3・2・1 が消えるか
- CTRPFの色変更・フォルダ色変更・ゲーミング（枠線、下画面、Mapper）
- 出現モンスター変更

まだの話：BP の設定を 1 画面にまとめる、HOME メニューで落ちた時の記録、武器・服の入手

## 8. 持ち主の好み

- 返事は日本語で短く、結論から。途中は 1 行ずつ。言い切るのは確認した事だけ
- 写真、いらない質問、面倒な実機の手順やログ集めは嫌い。条件を複雑にしない。頼まれていない物を足し戻さない
- 実機は New 3DS LL。更新データは常に入っている
- 配信していいかは、最後に段落を分けて聞く
