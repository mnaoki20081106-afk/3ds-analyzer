#!/bin/bash
# デコンパイルを作る: bash tools/re/decomp.sh [タイトルID]     7MB のコードで約 8 分。裏で動かす。終わるまでは dis と path で進める
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); D=${RE_HOME:-$HOME/re}; G=$(realpath "$D/${1:-current}")
export PATH=$PATH:/nix/var/nix/profiles/default/bin; N=/nix/store/9qkjmr77xzjb2sd2l1inij0b3k2y5ia8-ghidra-12.2
[ -d $N ] || nix-store --realise $N --option substituters https://cache.nixos.org --option require-sigs true >/dev/null 2>&1
s=$(date +%s); GAME=$(basename "$G") python3 "$H/an.py" starts "$G/starts.txt"; rm -rf "$G/gh"; mkdir "$G/gh"
export GHIDRA_HEADLESS_MAXMEM=${MEM:-10G}
$N/bin/ghidra-analyzeHeadless "$G/gh" p -import "$G/code.elf" -processor ARM:LE:32:v6 -scriptPath "$H/ghidra" -postScript Seed.java "$G/starts.txt" -postScript Dump.java "$G/all.c.part" > "$G/ghidra.log" 2>&1 || { tail -20 "$G/ghidra.log"; exit 1; }
grep -h SEEDED "$G/ghidra.log"; grep DUMPED "$G/ghidra.log" || { tail -20 "$G/ghidra.log"; exit 1; }
mv "$G/all.c.part" "$G/all.c"; rm -rf "$G/gh" "$G/index.pkl"; xz -T0 -kf "$G/all.c"
echo "できた: $G/all.c $(( $(date +%s)-s )) 秒。$G/all.c.xz を 3ds-workspace に保存すると次から待たない"
