#!/bin/bash
# 準備: bash tools/re/setup.sh <タイトルID> [手元の材料のフォルダ]     何度動かしてもよい
# 最後に setup.sh したゲームが対象（~/re/current）。2 つ以上のゲームを同時に触る時は、道具の前に GAME=<タイトルID> を付ける（current より優先）
# 材料は非公開の 3ds-workspace の Release（タグ = タイトルID）から取る。大きいデータは名前だけ出す（取る時は get.sh）
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); D=${RE_HOME:-$HOME/re}; ID=${1:?タイトルID（16 桁）}; ID=${ID^^}; SRC=${2:-}
[[ $ID =~ ^000400[0-9A-F]{10}$ ]] || { echo "タイトルIDの形が違う: $ID"; exit 2; }
ID=${ID:0:7}0${ID:8}; G=$D/$ID; mkdir -p "$G"; ln -sfn "$ID" "$D/current"
WS=${WORKSPACE_REPO:-$(git -C "$H" remote get-url origin | sed -E 's#(\.git)?/?$##;s#.*[:/]([^/:]+)/[^/]+$#\1#')/3ds-workspace}     # 材料の置き場 = 同じ持ち主の 3ds-workspace
# 足りない道具を、作業の途中ではなく、ここで全部出す
no(){ echo "[足りない] $1 … $2"; }; has(){ local x; for x; do command -v "$x" >/dev/null || return 1; done; }
has clang ld.lld llvm-objcopy llvm-nm || no "clang / ld.lld / llvm" "AR コードの asm と probe（apt-get install -y clang lld llvm）"
has curl || no curl "AR コードが届いたかの確認"
python3 -c 'import numpy' 2>/dev/null || no numpy "メニューの一覧とプレビュー（pip install numpy）"
has node || no node "preview.py --check だけ"
[ -d "$D/devkitpro" ] || has docker dockerd || no docker "3gx のビルド（最初の 1 回だけ使う）"
[ -n "$SRC" ] || { has gh && gh api "repos/$WS" -q .id >/dev/null 2>&1; } || no "$WS を読む権限（gh）" "材料。この会話に push で付けるか、2 つ目にフォルダを渡す"
[ -d "$D/lib/unicorn" ] || pip install -q --no-index --no-deps --find-links="$H/wheels" --target "$D/lib" unicorn capstone 2>&1 | grep -v WARNING || true
if [ -n "$SRC" ]; then cp -u "$SRC"/* "$G"/
else
  gh api "repos/$WS/releases/tags/$ID" -q '.assets[]|"\(.name)\t\(.size)"' > "$G/.release" 2>"$G/.err" || {
    grep -q 404 "$G/.err" && echo "3ds-workspace に $ID の Release がまだ無い" || { cat "$G/.err"; echo "3ds-workspace を push で付けたか確かめる"; }; : > "$G/.release"; }
  for n in code.bin extheader.bin exdeta.code.bin exdeta.extheader.bin all.c.xz all.c.zip; do
    if grep -q "^$n"$'\t' "$G/.release"; then bash "$H/get.sh" "$ID" "$n" & fi; done; wait
  if [ ! -f "$G/all.c" ] && [ ! -f "$G/all.c.xz" ] && grep -q '^toolbox.tar.xz' "$G/.release"; then   # 前の形で保存した物
    bash "$H/get.sh" "$ID" toolbox.tar.xz; tar xJf "$G/toolbox.tar.xz" -C "$G" --strip-components=2 ./snack/all.c; rm "$G/toolbox.tar.xz"; fi
fi
rm -f "$G/index.pkl" "$G/ptr.pkl"
python3 "$H/prep.py" "$G" "$ID"
[ -f "$G/all.c" ] || PATH=$PATH:/nix/var/nix/profiles/default/bin has nix-store || no "nix" "デコンパイル（decomp.sh が Ghidra を取るのに使う）"
[ "${GAME:-$ID}" = "$ID" ] || echo "注意: GAME=$GAME が付いている。道具は $ID ではなく $GAME を見る"
mkdir -p "$H/../../games/$ID"; L=$H/../../games/$ID/labels.csv; [ -f "$L" ] || echo 'addr,name,status,comment' > "$L"
GAME=$ID python3 "$H/an.py" info
