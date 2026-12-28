#!/usr/bin/env python3
"""解析の道具。番地はゲームの中の番地（16進、0x 無しでよい）。
  an.py path 42c580 [段数]   呼び出し元を上へたどる。labels.csv の実機の記録も出す ← 直す前に必ず
  an.py func 42c580          その番地を含む関数の C
  an.py dis 42c580 [行数|終わりの番地]
  an.py xref 5d4804          呼び出し元、参照
  an.py find ac212687 | find "文字列"
  an.py label 42c580 通る|通らない|効果なし|未確認 名前 [メモ]   分かった事を 1 行残す
"""
import bisect,csv,os,pickle,re,struct,sys
HERE=os.path.dirname(os.path.abspath(__file__));D=os.environ.get('RE_HOME',os.path.expanduser('~/re'));B=0x100000
sys.path.insert(0,D+'/lib');LAB=HERE+'/labels.csv'
ST=('通る','通らない','効果なし','未確認')
code=open(D+'/exdeta.dec.bin','rb').read();TEXT=0x7921a8
w=lambda a:struct.unpack_from('<I',code,a-B)[0]
def labels():
    o={}
    for r in csv.reader(open(LAB,encoding='utf-8')):
        if r and r[0]!='addr':o.setdefault(int(r[0],16),[]).append(r[1:])
    return o
def index():
    p=D+'/index.pkl'
    if os.path.exists(p):return pickle.load(open(p,'rb'))
    F={}                                                  # 関数 → all.c の位置
    for n in('all.c','svc.c'):
        t=open(D+'/'+n,'rb').read();m=[(int(x[1],16),x.start()) for x in re.finditer(rb'^// ==== ([0-9a-f]+).*$',t,re.M)]
        for i,(a,s) in enumerate(m):F.setdefault(a,(n,s,m[i+1][1] if i+1<len(m) else len(t)))
    C={}                                                  # 飛び先 → [飛ぶ命令]
    for i,(v,) in enumerate(struct.iter_unpack('<I',code[:TEXT-B&~3])):
        if v&0x0E000000==0x0A000000 and v>>28!=15:
            o=v&0xffffff;C.setdefault(B+i*4+8+(o-(o>>23<<24))*4,[]).append(B+i*4)
    x=(F,sorted(F),C);pickle.dump(x,open(p,'wb'));return x
F,K,C=index();L=labels()
def own(a):
    i=bisect.bisect_right(K,a)-1;return K[i] if i>=0 else a
def words(v):
    b=struct.pack('<I',v);i=-1;o=[]
    while (i:=code.find(b,i+1))>=0:
        if i%4==0:o.append(B+i)
    return o
def tag(a):return ''.join('  [%s] %s %s'%(r[1],r[0],r[2]) for r in L.get(a,[]))
def near(f):  # 関数の中の記録
    e=K[bisect.bisect_right(K,f)] if bisect.bisect_right(K,f)<len(K) else f+4
    return ''.join('\n%s    %x%s'%('',a,tag(a)) for a in sorted(L) if f<=a<e)
def dis(a,n=40):
    from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
    md=Cs(CS_ARCH_ARM,CS_MODE_ARM);md.skipdata=True;e=n if n>B else a+n*4
    for i in md.disasm(code[a-B:e-B],a):
        x=''
        if '[pc' in i.op_str and (m:=re.search(r'\[pc(?:, #(-?\w+))?\]',i.op_str)):
            t=i.address+8+int(m[1] or '0',0)
            if B<=t<B+len(code)-3:x=' ; =%x'%w(t)
        print('%x: %-8s %s%s%s'%(i.address,i.mnemonic,i.op_str,x,tag(i.address)))
def path(a,depth):
    f=own(a);print('%x （関数 %x）%s%s'%(a,f,tag(a),near(f)));seen={f}
    def up(f,d):
        cs=C.get(f,[]);p=words(f)
        if p:print('  '*d+'← 表やポインタから: '+' '.join('%x'%x for x in p[:6]))
        if not cs and not p:print('  '*d+'← 呼ぶ所が無い（使われていない関数か、途中の番地）')
        for g in sorted({own(c) for c in cs})[:12]:
            at=[c for c in cs if own(c)==g];print('  '*d+'← %x（%s）%s%s'%(g,' '.join('%x'%c for c in at[:3]),''.join(map(tag,at)),near(g)))
            if g not in seen and d<depth:seen.add(g);up(g,d+1)
    up(f,1)
def main():
    if len(sys.argv)<3:sys.exit(__doc__)
    c,v,r=sys.argv[1],sys.argv[2],sys.argv[3:];a=int(v,16) if re.fullmatch(r'(0x)?[0-9a-fA-F]+',v) else None
    if c=='path':path(a,int(r[0]) if r else 3)
    elif c=='dis':n=r[0] if r else '40';dis(a,int(n,16) if len(n)>4 else int(n))
    elif c=='func':
        f=own(a);n,s,e=F[f]
        with open(D+'/'+n,'rb') as h:h.seek(s);print(re.sub(r'FUN_00([0-9a-f]{6})',lambda m:m[0]+(' /*%s*/'%tag(int(m[1],16)).strip() if int(m[1],16) in L else ''),h.read(e-s).decode()))
    elif c=='xref':print('呼ぶ:',' '.join('%x(%x)'%(own(x),x) for x in C.get(a,[])),'\n参照:',' '.join('%x'%x for x in words(a)))
    elif c=='find':
        if a is not None:print('値:',' '.join('%x'%x for x in words(a)))
        for e in('utf-8','utf-16le'):
            for m in list(re.finditer(re.escape(v.encode(e)),code))[:20]:print(e,'%x'%(B+m.start()))
    elif c=='label':
        if len(r)<2 or r[0] not in ST:sys.exit(__doc__)
        csv.writer(open(LAB,'a',encoding='utf-8',newline=''),lineterminator='\n').writerow(['%06x'%a,r[1],r[0],' '.join(r[2:])])
    else:sys.exit(__doc__)
if __name__=='__main__':main()
