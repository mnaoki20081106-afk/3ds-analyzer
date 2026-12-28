#!/bin/bash
# 準備: bash tools/re/setup.sh <タイトルID> [手元の材料のフォルダ]     何度動かしてもよい
# 材料は非公開の 3ds-workspace の Release（タグ = タイトルID）から取る。大きいデータは名前だけ出す（取る時は get.sh）
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); D=${RE_HOME:-$HOME/re}; ID=${1:?タイトルID（16 桁）}; ID=${ID^^}; SRC=${2:-}
[[ $ID =~ ^000400[0-9A-F]{10}$ ]] || { echo "タイトルIDの形が違う: $ID"; exit 2; }
ID=${ID:0:7}0${ID:8}; G=$D/$ID; mkdir -p "$G"; ln -sfn "$ID" "$D/current"
[ -d "$D/lib/unicorn" ] || pip install -q --no-index --no-deps --find-links="$H/wheels" --target "$D/lib" unicorn capstone 2>&1 | grep -v WARNING || true
if [ -n "$SRC" ]; then cp -u "$SRC"/* "$G"/
else
  gh api "repos/mnaoki20081106-afk/3ds-workspace/releases/tags/$ID" -q '.assets[]|"\(.name)\t\(.size)"' > "$G/.release" 2>"$G/.err" || {
    grep -q 404 "$G/.err" && echo "3ds-workspace に $ID の Release がまだ無い" || { cat "$G/.err"; echo "3ds-workspace を push で付けたか確かめる"; }; : > "$G/.release"; }
  for n in code.bin extheader.bin exdeta.code.bin exdeta.extheader.bin all.c.xz all.c.zip; do
    if grep -q "^$n"$'\t' "$G/.release"; then bash "$H/get.sh" "$ID" "$n" & fi; done; wait
  if [ ! -f "$G/all.c" ] && [ ! -f "$G/all.c.xz" ] && grep -q '^toolbox.tar.xz' "$G/.release"; then   # 前の形で保存した物
    bash "$H/get.sh" "$ID" toolbox.tar.xz; tar xJf "$G/toolbox.tar.xz" -C "$G" --strip-components=2 ./snack/all.c; rm "$G/toolbox.tar.xz"; fi
fi
rm -f "$G/index.pkl"
python3 "$H/prep.py" "$G" "$ID"
mkdir -p "$H/../../games/$ID"; L=$H/../../games/$ID/labels.csv; [ -f "$L" ] || echo 'addr,name,status,comment' > "$L"
python3 "$H/an.py" info
