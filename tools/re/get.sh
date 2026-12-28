#!/bin/bash
# Release の材料を 1 つ取る: bash tools/re/get.sh <タイトルID> <ファイル名>
set -euo pipefail
G=${RE_HOME:-$HOME/re}/$1; A=repos/mnaoki20081106-afk/3ds-workspace/releases; mkdir -p "$G"
[ -f "$G/$2" ] && exit 0
i=$(gh api "$A/tags/$1" -q ".assets[]|select(.name==\"$2\").id"); [ -n "$i" ] || { echo "$2 は Release に無い"; exit 1; }
gh api "$A/assets/$i" -H 'Accept: application/octet-stream' > "$G/$2.part"; mv "$G/$2.part" "$G/$2"
