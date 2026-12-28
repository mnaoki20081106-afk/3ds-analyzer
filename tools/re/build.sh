#!/bin/bash
# 開発用ビルド: bash tools/re/build.sh [Snackworld.3gx のクローン]
# 配信用: V=v1.0.154 bash tools/re/build.sh   （updater.bin も作る）
# 中身が変わったファイルだけ写すので、変えた所だけコンパイルされる。出力は $RE_HOME/build
set -euo pipefail
D=${RE_HOME:-$HOME/re}; R=${1:-/home/user/Snackworld.3gx}; R=$(realpath "$R"); mkdir -p "$D/build"
python3 - "$R" "$D/build" <<'P'
import filecmp,os,shutil,subprocess,sys
R,B=sys.argv[1:];DIRS=('Sources','Includes','ctrpf','lib','data','assets','tools')
want=[f for f in subprocess.check_output(['git','-C',R,'ls-files','-co','--exclude-standard'],text=True).splitlines()
      if (f.split('/')[0] in DIRS or f in('Makefile','3gx.ld','Snackworld.plgInfo')) and os.path.isfile(R+'/'+f)]
for d in DIRS:
    for p,_,fs in os.walk(B+'/'+d):
        for f in fs:
            q=os.path.join(p,f)
            if os.path.relpath(q,B) not in want:os.remove(q);shutil.rmtree(B+'/Build',1)
for f in want:
    s,t=R+'/'+f,B+'/'+f
    m=f=='Makefile'
    data=open(s,'rb').read()+(b'\n.SECONDARY:\n$(OUTPUT).elf : $(OFILES)\n' if m else b'')   # ELF を残す。並列でも順番を守らせる
    if not os.path.exists(t) or open(t,'rb').read()!=data:
        os.makedirs(os.path.dirname(t),exist_ok=True);open(t,'wb').write(data)
P
export DEVKITPRO="$D/devkitpro" DEVKITARM="$D/devkitpro/devkitARM" PATH="$D/devkitpro/tools/bin:$PATH"
V=${V:-dev}; cd "$D/build"
[ "$(cat .v 2>/dev/null)" = "$V" ] || { grep -rlE "PLUGIN_VERSION" Sources Includes ctrpf | xargs -r touch; echo "$V" > .v; }
make -j"$(nproc)" VERSION="$V" COMMIT=0 > make.log 2>&1 || { grep -nE 'error|undefined' make.log | head -20; exit 1; }
grep -iE 'warning' make.log | grep -v BIT | head -5 || true
ls -l Snackworld.3gx Snackworld.elf | awk '{print $5,$9}'
[ "$V" = dev ] || { sh tools/ext/updater/build.sh > updater.log 2>&1 || { tail -20 updater.log; exit 1; }; find . -name updater.bin | xargs ls -l | awk '{print $5,$9}'; }
