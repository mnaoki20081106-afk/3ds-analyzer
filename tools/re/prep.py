#!/usr/bin/env python3
"""材料を確かめて解析できる形にする（setup.sh から呼ばれる）: prep.py <材料のフォルダ> [タイトルID]
更新データ（exdeta.*）があればそちらを使う。dec.bin、seg.json、code.elf を作る。0 = 使える、3 = 材料が足りない"""
import glob,json,lzma,os,struct,sys,zipfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from uncompress_code import uncompress
d,tid=sys.argv[1],(sys.argv[2:]+[''])[0];p=lambda n:os.path.join(d,n);has=lambda n:os.path.isfile(p(n))
def load(x):
    c,h=open(p(x+'code.bin'),'rb').read(),open(p(x+'extheader.bin'),'rb').read()
    s=[struct.unpack_from('<3I',h,o) for o in(0x10,0x20,0x30)];bss,=struct.unpack_from('<I',h,0x3c);n=sum(q*0x1000 for _,q,_ in s)
    if len(c)!=n and h[0xd]&1:c=uncompress(c)
    if len(c)!=n:sys.exit('%scode.bin と extheader.bin の組が合わない（%#x、正しくは %#x）。同じ版どうしか、暗号化されたままでないか確かめる'%(x,len(c),n))
    return c,s,bss,'%016X'%struct.unpack_from('<Q',h,0x200)[0],struct.unpack_from('<H',h,0xe)[0]
up=has('exdeta.code.bin') and has('exdeta.extheader.bin');base=has('code.bin') and has('extheader.bin')
if up or base:
    c,s,bss,t,ver=load('exdeta.' if up else '')
    norm=lambda t:t[:7]+'0'+t[8:]                        # 0004000E… は更新データ。本体の ID にそろえる
    if tid and norm(t)!=norm(tid):sys.exit('タイトルIDが違う: 材料は %s、指定は %s'%(t,tid))
    open(p('dec.bin'),'wb').write(c)
    seg=dict(id=norm(t),source='更新データ' if up else '本体',version=ver,text=[s[0][0],s[0][0]+s[0][2]],rodata=[s[1][0],s[1][0]+s[1][2]],data=[s[2][0],s[2][0]+s[2][2]],end=s[2][0]+s[2][2]+bss)
    json.dump(seg,open(p('seg.json'),'w'))
    ph=b'';off=0;H=0x1000                                 # Ghidra 用の ELF（.text rx / .rodata r / .data+.bss rw）
    for i,((a,q,u),f) in enumerate(zip(s,(5,4,6))):ph+=struct.pack('<8I',1,H+off,a,a,q*0x1000,(max(u+bss,q*0x1000) if i==2 else q*0x1000),f,0x1000);off+=q*0x1000
    open(p('code.elf'),'wb').write((b'\x7fELF\1\1\1'+bytes(9)+struct.pack('<HHIIIIIHHHHHH',2,40,1,s[0][0],52,0,0x5000000,52,32,3,0,0,0)+ph).ljust(H,b'\0')+c)
for z in glob.glob(p('all.c.*')):                         # デコンパイル
    if has('all.c'):break
    data=lzma.open(z).read() if z.endswith('.xz') else zipfile.ZipFile(z).read(zipfile.ZipFile(z).namelist()[0]) if z.endswith('.zip') else None
    if data:open(p('all.c'),'wb').write(data)
if has('all.c'):
    with open(p('all.c'),'rb') as f:ok=b'\n// ==== ' in b'\n'+f.read(1<<20)
    if not ok:os.rename(p('all.c'),p('all.other.c'));print('all.c の形が違う（関数ごとの「// ==== 番地」が無い）。こちらで作り直す')
rel=[l.split('\t') for l in open(p('.release'),encoding='utf-8').read().splitlines()] if has('.release') else []
fs=['%s（%d MB）'%(n,int(z)>>20) for n,z in rel if n.lower().endswith(('.fa','.zip','.7z')) or n.lower().startswith('romfs')]
rows=[(base,'必須','code.bin + extheader.bin','ゲーム本体'),(up,'必須（更新データを入れて遊んでいるなら）','exdeta.code.bin + exdeta.extheader.bin','更新データ'),
 (has('all.c'),'あれば速い','all.c.xz','Ghidra のデコンパイル。無ければ decomp.sh で作れる'),
 (bool(fs),'データを触る時だけ','romfs.bin か *.fa','ゲームのデータ。'+' '.join(fs))]
for ok,need,n,what in rows:print('[%s] %-24s %s: %s'%('ある' if ok else '無い',n,need,what))
if not(up or base):print('→ 必須の材料が無い。SKILL.md「0. 材料」のとおり、一式をまとめて 1 回で頼む');sys.exit(3)
print('使うコード: %s（版 %d） %s  .text %#x-%#x'%(seg['source'],ver,seg['id'],*seg['text']))
if not up:print('注意: 更新データが無い。更新データを入れて遊んでいると番地が全部ずれる')
