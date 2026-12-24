#!/bin/bash
# usage: decompile.sh plugin.3gx outdir names.txt   (needs GHIDRA_HEADLESS=/path/to/analyzeHeadless)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
in=$(realpath "$1"); mkdir -p "$2"; out=$(realpath "$2"); names=$(realpath "$3")
work=${WORK:-$(mktemp -d)}; mkdir -p "$work/proj"
python3 -I "$here/3gx2elf.py" "$in" "$work/plugin.elf" "$work/exidx.txt"
python3 -I "$here/find_seeds.py" "$work/plugin.elf" "$work/exidx.txt" "$work/funcs.txt" "$work/strs.txt"
"$GHIDRA_HEADLESS" "$work/proj" plugin -import "$work/plugin.elf" -overwrite -processor ARM:LE:32:v6 \
  -scriptPath "$here/ghidra_scripts" \
  -preScript PreSeed.java "$work/funcs.txt" "$work/strs.txt" "$names" \
  -postScript ExportC.java "$out" "$names" > "$work/ghidra.log" 2>&1 || { tail -40 "$work/ghidra.log"; exit 1; }
grep -E 'PreSeed:|ExportC|names:|FAILED|ERROR|pcode error' "$work/ghidra.log"
echo "Ghidra project: $work/proj"
