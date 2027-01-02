#!/bin/bash
# 開発用ビルド: bash tools/re/build.sh <プラグインのリポジトリのクローン>
# 比べる・配信する時は ship.py がこれを呼ぶ。V=v1.0.154 を付けると updater.bin も作る
# 中身が変わったファイルだけ写すので、変えた所だけコンパイルされる。出力は $RE_HOME/current/build
set -euo pipefail
D=${RE_HOME:-$HOME/re}; R=$(realpath "${1:?プラグインのリポジトリ}"); C=$D/current; [ -e "$C" ] || C=$D/nogame; W=$(realpath -m "$C")/build; mkdir -p "$W"
[ -n "${NOSRC:-}" ] || [ "$(basename "$R")" = template ] || ln -sfn "$R" "$W/../src"     # an.py feat が読むクローン
if [ ! -d "$D/devkitpro" ]; then   # ビルドの道具を 1 回だけ取り出す。以後 docker は使わない
  P=; docker info >/dev/null 2>&1 || { dockerd > "$D/dockerd.log" 2>&1 & P=$!; for i in $(seq 80); do docker info >/dev/null 2>&1 && break; sleep .25; done; }
  C=$(docker create pablomk7/libctrpf:0.7.4 2>/dev/null); docker cp "$C":/opt/devkitpro "$D/dkp.tmp" >/dev/null 2>&1; docker rm "$C" >/dev/null
  mv "$D/dkp.tmp" "$D/devkitpro"; [ -z "$P" ] || kill "$P"
fi
python3 - "$R" "$W" <<'P'
import os,shutil,subprocess,sys
R,B=sys.argv[1:];NO=('dist','docs','.github','.claude')
want={f for f in subprocess.check_output(['git','-c','core.quotePath=false','-C',R,'ls-files','-co','--exclude-standard'],text=True).splitlines() if f.split('/')[0] not in NO and os.path.isfile(R+'/'+f)}
old=set(open(B+'/.files').read().splitlines()) if os.path.exists(B+'/.files') else set()
for f in old-want:                                      # 消えたファイルは写しからも消し、全部作り直す
    if os.path.exists(B+'/'+f):os.remove(B+'/'+f)
    shutil.rmtree(B+'/Build',1)
open(B+'/.files','w').write('\n'.join(sorted(want)))
for f in want:
    s,t=R+'/'+f,B+'/'+f
    m=f=='Makefile'
    data=open(s,'rb').read()+(b'\n.SECONDARY:\n$(OUTPUT).elf : $(OFILES)\n' if m else b'')   # ELF を残す。並列でも順番を守らせる
    if not os.path.exists(t) or open(t,'rb').read()!=data:
        os.makedirs(os.path.dirname(t),exist_ok=True);open(t,'wb').write(data)
P
export DEVKITPRO="$D/devkitpro" DEVKITARM="$D/devkitpro/devkitARM" PATH="$D/devkitpro/tools/bin:$PATH"
V=${V:-dev}; cd "$W"
[ "$(cat .v 2>/dev/null)" = "$V" ] || { grep -rlE "PLUGIN_VERSION" --include=*.[ch]* --exclude-dir=Build . | xargs -r touch; echo "$V" > .v; }
N=$(basename "$(ls ./*.plgInfo | head -1)" .plgInfo); for f in ./*.3gx ./*.elf ./*.map; do [ "$(basename "${f%.*}")" = "$N" ] || rm -f "$f"; done     # 名前を変える前の物を残さない
make -j"$(nproc)" VERSION="$V" COMMIT=0 > make.log 2>&1 || { grep -nE 'error|undefined' make.log | head -20; exit 1; }
grep -iE 'warning' make.log | grep -v BIT | head -5 || true
ls -l ./*.3gx ./*.elf | awk '{print $5,$9}'
U=ext/updater.bin     # 3gx の名前を中に持つので、名前か部品が変わったら作り直す
[ "$V" = dev ] && [ -f $U ] && [ -z "$(find Includes/Plugin.hpp tools/ext/updater -newer $U)" ] || [ ! -f tools/ext/updater/build.sh ] || { sh tools/ext/updater/build.sh > updater.log 2>&1 || { tail -20 updater.log; exit 1; }; find . -name updater.bin | xargs ls -l | awk '{print $5,$9}'; }
[ ! -f tools/pack.py ] || python3 tools/pack.py "./$N.3gx" "$V"
