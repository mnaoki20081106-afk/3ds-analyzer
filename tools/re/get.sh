#!/bin/bash
# Release の材料を 1 つ取る: bash tools/re/get.sh <タイトルID> <ファイル名>
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); G=${RE_HOME:-$HOME/re}/$1; A=repos/${WORKSPACE_REPO:-$(git -C "$H" remote get-url origin | sed -E 's#(\.git)?/?$##;s#.*[:/]([^/:]+)/[^/]+$#\1#')/3ds-workspace}/releases; mkdir -p "$G"
[ -f "$G/$2" ] && exit 0
i=$(gh api "$A/tags/$1" -q ".assets[]|select(.name==\"$2\").id"); [ -n "$i" ] || { echo "$2 は Release に無い"; exit 1; }
gh api "$A/assets/$i" -H 'Accept: application/octet-stream' > "$G/$2.part"; mv "$G/$2.part" "$G/$2"
