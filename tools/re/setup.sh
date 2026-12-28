#!/bin/bash
# 環境を作る: bash tools/re/setup.sh   （もう一度動かしても壊れない）
# ゲームのデータは非公開の 3ds-workspace から取る。このリポジトリには入れない
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); D=${RE_HOME:-$HOME/re}; ID=00040000001C1800; mkdir -p "$D"
[ -d "$D/lib/unicorn" ] || pip install -q --no-index --no-deps --find-links="$H/wheels" --target "$D/lib" unicorn capstone 2>&1 | grep -v WARNING || true
if [ ! -f "$D/all.c" ]; then
  A=repos/mnaoki20081106-afk/3ds-workspace/releases
  i=$(gh api $A/tags/$ID -q '.assets[]|select(.name=="toolbox.tar.xz").id')
  gh api $A/assets/$i -H 'Accept: application/octet-stream' > "$D/t.xz"
  tar xJf "$D/t.xz" -C "$D" --strip-components=2 ./snack/exdeta.dec.bin ./snack/svc.c ./snack/all.c; rm "$D/t.xz"
fi
if [ ! -d "$D/devkitpro" ]; then   # ビルドの道具を取り出す。以後 docker は使わない
  P=; docker info >/dev/null 2>&1 || { dockerd > "$D/dockerd.log" 2>&1 & P=$!; for i in $(seq 80); do docker info >/dev/null 2>&1 && break; sleep .25; done; }
  C=$(docker create pablomk7/libctrpf:0.7.4); docker cp "$C":/opt/devkitpro "$D/dkp.tmp" >/dev/null 2>&1; docker rm "$C" >/dev/null
  mv "$D/dkp.tmp" "$D/devkitpro"; [ -z "$P" ] || kill $P
fi
python3 "$H/an.py" dis 100000 1 >/dev/null && echo "準備OK: $D"
