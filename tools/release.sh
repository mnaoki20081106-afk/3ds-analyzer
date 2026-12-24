#!/bin/bash
# Build the plugin and publish it as release v2.MINOR.0 of this repository.
# usage: release.sh original-2.7.0.3gx JPDict.bin MINOR "release notes (shown on the console)"
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
orig=$1 dict=$2 minor=$3 notes=$4 repo=${REPO:-mnaoki20081106-afk/3ds-analyzer}
tag=v2.$minor.0 work=$(mktemp -d)
python3 -I "$here/patch_yota.py" "$orig" "$work/NovaPlugin.3gx" Nova "$repo" "$minor"
[ "$(head -c 4 "$dict")" = JPD1 ] || { echo "not a dictionary: $dict"; exit 1; }
cp "$dict" "$work/JPDict.bin"
# draft first: consoles must never see a release whose files are still uploading
id=$(gh api "repos/$repo/releases" -f tag_name="$tag" -f name="$tag" -f body="$notes" \
  -f target_commitish="$(git -C "$here" rev-parse HEAD)" -F draft=true --jq .id)
for f in NovaPlugin.3gx JPDict.bin; do
  gh api -X POST "https://uploads.github.com/repos/$repo/releases/$id/assets?name=$f" \
    -H 'Content-Type: application/octet-stream' --input "$work/$f" --jq '"\(.name) \(.size) \(.digest)"'
done
gh api -X PATCH "repos/$repo/releases/$id" -F draft=false -f make_latest=true --jq .html_url
sha256sum "$work"/*
