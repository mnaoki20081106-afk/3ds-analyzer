#!/usr/bin/env python3
"""解析の道具。番地はゲームの中の番地（16進、0x 無しでよい）。最後に setup.sh したゲームが対象（別のゲームは GAME=<タイトルID> を前に付ける）。
  an.py info                 今のゲーム、材料、記録の数
  func・path・xref は番地をいくつでも並べてよい。まとめると約 10 倍速い（1 個ずつ起動しない）
  an.py path 42c580 [段数]   呼び出し元を上へたどる。labels.csv の実機の記録も出す ← 直す前に必ず
  an.py func 42c580 [番地…]  短くした C（u4 = undefined4、p1 = param_1、F_ = 関数、D_ = データ）。raw = 元のまま
                             200 行を超える関数は要約（呼ぶ関数・文字列・分岐と行番号）。120-260 = その行だけ、all = 全文
  an.py dis 42c580 [行数|終わりの番地] [t]   t = Thumb
  an.py xref 5d4804          呼び出し元、参照
  an.py field d14 [r]        構造体の +0xd14 に書く命令を関数ごとに（r = 読む命令）。書いた値が戻される時に使う
  an.py find 宝箱            関数の名前（names.csv = 静的解析のメモとゲーム内の名前。実機の証拠ではない）、文字列とそれを使う関数
  an.py feat 壁貫通          もう作った機能: ソースの行、仕掛ける番地と元の命令、記録、メモの節、前の版 ← 直す・足す時は最初に
  seed.py 集.txt 何か.3gx    配布されている AR コード集・3gx を種として読む（別の道具。引数なしで使い方）
  an.py find ac212687 | find "文字列"
  an.py label 42c580 通る|通らない|効果なし|未確認 名前 [メモ]   分かった事を 1 行残す。番地だけなら、その番地の記録を全部出す
"""
import bisect,csv,json,os,pickle,re,struct,sys
HERE=os.path.dirname(os.path.abspath(__file__));D=os.path.realpath(os.path.join(os.environ.get('RE_HOME',os.path.expanduser('~/re')),os.environ.get('GAME','current')))
sys.path.insert(0,os.path.dirname(D)+'/lib')
if not os.path.exists(D+'/seg.json'):sys.exit('先に bash tools/re/setup.sh <タイトルID>')
SEG=json.load(open(D+'/seg.json'));B,TEXT=SEG['text'];LAB=os.path.join(HERE,'../../games',SEG['id'],'labels.csv')
ST=('通る','通らない','効果なし','未確認')
code=open(D+'/dec.bin','rb').read()
w=lambda a:struct.unpack_from('<I',code,a-B)[0]
def labels():
    o={}
    for r in csv.reader(open(LAB,encoding='utf-8')):
        if r and r[0]!='addr':o.setdefault(int(r[0],16),[]).append(r[1:])
    return o
def starts(ws,BLT):
    """関数の始まり。BL の先、表が指す所、戻る命令の直後の push。Ghidra は表からしか呼ばれない関数（毎フレームの処理など）を見落とす"""
    n=len(ws);o=set()
    end=lambda i:i>0 and((v:=ws[i-1])&0x0fffffff==0x012fff1e or v&0xffff8000==0xe8bd8000 or v>>24==0xea or B<=v<SEG['end'] or v&0xfffff000==0xe49df000)
    push=lambda i:ws[i]&0xffff4000==0xe92d4000
    for t in BLT:
        if t%4==0 and(push((t-B)//4) or end((t-B)//4)):o.add(t)
    for i,v in enumerate(struct.unpack('<%dI'%(len(code)//4),code[:len(code)//4*4])):
        if B<v<TEXT and v%4==0 and(push(j:=(v-B)//4) or i>=n and end(j) and ws[j]>>28==14):o.add(v)
        if i<n and push(i) and end(i):o.add(B+i*4)
    return o
def index():
    p=D+'/index.pkl';F={};C={};T=set()
    if os.path.exists(p):return pickle.load(open(p,'rb'))
    for n in('all.c','svc.c'):                            # 関数 → C の位置
        if not os.path.exists(D+'/'+n):continue
        t=open(D+'/'+n,'rb').read();m=[(int(x[1],16),x.start()) for x in re.finditer(rb'^// ==== ([0-9a-f]+).*$',t,re.M)]
        for i,(a,o) in enumerate(m):F.setdefault(a,(n,o,m[i+1][1] if i+1<len(m) else len(t)))
    n=len(F);ws=struct.unpack('<%dI'%((TEXT-B)//4),code[:(TEXT-B)//4*4]);BLT=set()
    for i,v in enumerate(ws):                             # 飛び先 → [飛ぶ命令]
        if v&0x0E000000==0x0A000000:
            o=v&0xffffff;t=B+i*4+8+(o-(o>>23<<24))*4;x=v>>28==15
            if x:t+=v>>23&2
            if B<=t<TEXT:
                C.setdefault(t,[]).append(B+i*4)
                if v>>24&1:BLT.add(t);T|={t} if x else set()
    full=os.path.exists(D+'/all.c') and open(D+'/all.c','rb').read(10)==b'// starts '
    if not full:                                          # C に無い関数。入れないと、隣の無関係な関数として扱ってしまう
        for t in starts(ws,BLT):F.setdefault(t,None)
    x=(F,sorted(F),C,T);pickle.dump(x,open(p,'wb'));return x
F,K,C,THUMB=index();L=labels()
GJ=os.path.join(os.path.dirname(LAB),'game.json');GAME=json.load(open(GJ,encoding='utf-8')) if os.path.exists(GJ) else {}
if L and GAME.get('version') not in(None,SEG['version']):   # 記録の番地は、その版だけの物
    print('注意: 記録は版 %s の番地。今のコードは版 %s なので使わない'%(GAME['version'],SEG['version']),file=sys.stderr);L={}
NP=LAB[:-10]+'names.csv';NM={int(r[0],16):('候補? ' if r[2:] and r[2][:2]=='候補' else '')+r[1] for r in csv.reader(open(NP,encoding='utf-8')) if r[0]!='addr'} if os.path.exists(NP) and not(GAME.get('version') not in(None,SEG['version'])) else {}
def name(a):return ' 「%s」'%NM[a] if a in NM else ''
def own(a):
    i=bisect.bisect_right(K,a)-1;return K[i] if i>=0 else a
def words(v):
    b=struct.pack('<I',v);i=-1;o=[]
    while (i:=code.find(b,i+1))>=0:
        if i%4==0:o.append(B+i)
    return o
def tag(a):                                               # 記録は最新の 1 件。古い物は件数と結果だけ
    v=L.get(a,[]);o=v[:-1]
    return name(a)+''.join('  [%s] %s %s'%(r[1],r[0],r[2]) for r in v[-1:])+('（旧 %d 件: %s）'%(len(o),' '.join(dict.fromkeys(r[1] for r in o))) if o else '')
def near(f,skip=()):  # 関数の中の記録
    e=K[bisect.bisect_right(K,f)] if bisect.bisect_right(K,f)<len(K) else f+4
    return ''.join('\n%s    %x%s'%('',a,tag(a)) for a in sorted(L) if f<=a<e and a not in skip)
def dis(a,n=40,t=False):
    from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM,CS_MODE_THUMB
    t=t or a%4==2 or own(a) in THUMB;md=Cs(CS_ARCH_ARM,CS_MODE_THUMB if t else CS_MODE_ARM);md.skipdata=True;e=n if n>B else a+n*4
    for i in md.disasm(code[a-B:e-B],a):
        x=''
        if '[pc' in i.op_str and (m:=re.search(r'\[pc(?:, #(-?\w+))?\]',i.op_str)):
            q=(i.address+4&~3 if t else i.address+8)+int(m[1] or '0',0)
            if B<=q<B+len(code)-3:x=' ; =%x'%w(q)
        print('%x: %s %s%s%s'%(i.address,i.mnemonic,i.op_str,x,tag(i.address)))
def consts():
    """命令の中の定数で、データの番地を指す物 → [定数の場所]"""
    p=D+'/ptr.pkl'
    if os.path.exists(p):return pickle.load(open(p,'rb'))
    P={}
    for i,v in enumerate(struct.unpack('<%dI'%((TEXT-B)//4),code[:(TEXT-B)//4*4])):
        if TEXT<=v<SEG['end']:P.setdefault(v,[]).append(B+i*4)
    pickle.dump(P,open(p,'wb'));return P
PTR=None
def table(a):
    """関数の番地が並ぶ表の中の a → (表の始まり, 使う所, 呼ぶ表か)。使う所 = (命令, 関数, 種類)。呼 = 番号で選んで飛ぶ、作 = 物に表を付けるだけ、? = どちらか決められない"""
    global PTR
    PTR=PTR or consts();s=a
    while s not in PTR:
        s-=4
        if s<TEXT or a-s>0x400 or not((v:=w(s))==0 or v in F):return None
    u=[]
    for x in PTR[s]:
        f=own(x);call='?'
        for i in range(max(f,x-0x1000),x,4):
            v=w(i)
            if v&0x0f7f0000!=0x051f0000 or i+8+(v&0xfff)*(1 if v>>23&1 else -1)!=x:continue
            r=v>>12&15                                     # 表[番号] を読んで飛ぶ: ldr X,[r,Y,lsl #2]
            for j in range(i+4,min(i+0x30,TEXT),4):
                y=w(j)
                if y&0x0e500ff0==0x06100100 and y>>16&15==r or y&0x0fe00ff0==0x00800100 and y>>16&15==r:call='呼';break
                if y&0x0f700000==0x05000000 and y>>12&15==r or y&0x0fd00000==0x08800000 and y>>r&1 and y>>16&15!=r:call='作';break
                if y>>26&3==1 and y>>12&15==r and y>>20&1:break      # 別の値で上書き
            u.append((i,f,call))
    return (s,u) if u else None
def path(a,depth):
    f=own(a);print('%x （関数 %x%s）%s%s'%(a,f,'' if a==f else name(f),tag(a),near(f,(a,))));seen={f}
    def up(f,d):
        cs=C.get(f,[]);p=words(f)
        k={}
        for x in p:
            q=table(x) if x>=TEXT else None
            k.setdefault((q[0],tuple(q[1])) if q else None,[]).append(x)
        n=[x for x in k.get(None,[]) if x>=TEXT];g={}
        for x in k.get(None,[]):
            if x<TEXT:g.setdefault(own(x),[]).append(x)
        if n:print('  '*d+'← 表やポインタから: '+' '.join('%x'%x for x in n[:6]))
        if g:print('  '*d+'← 番地を値として使う所（渡すか登録するだけ。呼ぶのは渡した先）: '+' '.join('%x%s'%(f,name(f)) for f in list(g)[:6]))
        for (s,u),xs in [x for x in k.items() if x[0]][:6]:
            c=[x for x in u if x[2]=='呼'];h=[x for x in u if x[2]!='呼'];print('  '*d+'← 表 %x の %s 番目。'%(s,' '.join('%d'%((x-s)//4) for x in xs[:4]))+('番号で選んで呼ぶ所:' if c else ('この表を物に付ける所（作る所。呼ぶ所ではない）: ' if all(x[2]=='作' for x in h) else 'この表を読む所（呼ぶ所かは dis で見る）: ')+' '.join('%x%s（%x）'%(f,name(f),i) for i,f,_ in h[:3])))
            for i,f,_ in c[:3]:
                print('  '*(d+1)+'← %x%s（%x）%s'%(f,name(f),i,near(f)))
                if f not in seen and d+1<depth:seen.add(f);up(f,d+2)
        if not cs and not p:print('  '*d+'← 呼ぶ所が無い（使われていない関数か、途中の番地）')
        for g in sorted({own(c) for c in cs})[:12]:
            at=[c for c in cs if own(c)==g];print('  '*d+'← %x%s（%s）%s%s'%(g,'' if g in L else name(g),' '.join('%x'%c for c in at[:3]),''.join(map(tag,at)),near(g)))
            if g not in seen and d<depth:seen.add(g);up(g,d+1)
    up(f,1)
def field(n,rd=False):
    G={};k=0
    for i,v in enumerate(struct.unpack('<%dI'%((TEXT-B)//4),code[:(TEXT-B)//4*4])):
        if v>>28==15 or v>>16&15 in(13,15) or v>>25&7 not in(0,2,6) or not v&1<<24:continue
        c=v>>25&7;up=v>>23&1
        if c==2:o=v&0xfff;L_=v>>20&1                                      # ldr str ldrb strb
        elif c==0:
            if v&0x90!=0x90 or not v&0x60 or not v&1<<22:continue
            o=v>>4&0xf0|v&15;L_=0 if v&0x60==0x60 and not v>>20&1 else 0 if v&0x60==0x20 and not v>>20&1 else 1   # ldrh strh ldrd strd
        else:
            if v>>9&7!=5 or v&1<<21:continue
            o=(v&255)*4;L_=v>>20&1                                        # vldr vstr
        if up and o==n and L_==rd:G.setdefault(own(B+i*4),[]).append(B+i*4);k+=1
    print('+%#x に%s命令 %d 個、関数 %d 個。別の構造体の物も混ざる（基準のレジスタが何かは dis で見る）。stm・memcpy・足し算した番地からの物は出ない'%(n,'読む' if rd else '書く',k,len(G)))
    for f,a in sorted(G.items(),key=lambda x:(not any(f_ in L for f_ in x[1]) and x[0] not in L,x[0]))[:60]:print('%x: %s%s%s'%(f,' '.join('%x'%x for x in a[:6]),tag(f),''.join(map(tag,a))))
    if len(G)>60:print('… ほか %d 関数。よく使うオフセットなので、番地を絞ってから dis で見る'%(len(G)-60))
def info():
    n=sum(1 for v in F.values() if v);print('%s %s 版%d  .text %x-%x .rodata %x- .data %x- 終わり %x'%(SEG['id'],SEG['source'],SEG['version'],B,TEXT,SEG['rodata'][0],SEG['data'][0],SEG['end']))
    print('関数 %d（C あり %d）  記録 %d 件'%(len(F),n,sum(map(len,L.values()))))
    print(open(GJ,encoding='utf-8').read().strip() if GAME else '初めてのゲーム。games/%s/game.json を作る（形はほかのゲームのを見る）'%SEG['id'])
SHORT=[(r'\bundefined([1248])\b',r'u\1'),(r'\bundefined\b','u1'),(r'\bparam_(\d+)',r'p\1'),(r'\bFUN_00([0-9a-f]{6})\b',r'F_\1'),(r'\bDAT_00([0-9a-f]{6})\b',r'D_\1'),(r'\bPTR_DAT_00([0-9a-f]{6})\b',r'P_\1')]
def thin(t):
    """C を意味を変えずに短くする。空行と字下げを詰め、変数の宣言を型ごとに 1 行、長い名前を短くする"""
    d={};o=[];head=1
    for l in t.split('\n'):
        x=l.strip()
        if not x or x=='{' and not l[0]==' ' :continue
        if head and(m:=re.fullmatch(r'  (?!return|goto)((?:unsigned |signed |long |struct |code )*\w+) (\**)(\w+)((?: ?\[\w+\])*);',l)):d.setdefault(m[1],[]).append(m[2]+m[3]+m[4].replace(' ',''));continue
        if l[0]==' ':
            if head:o+=['%s %s;'%(k,','.join(v)) for k,v in d.items()]
            head=0
        n=len(l)-len(l.lstrip())
        if o and not head and o[-1][-1:] not in(';','{','}',':') and not x.startswith(('{','}')) and n>12 and o[-1][-1:] in(',','(','|','&','+','-','*','=','<','>','?','/','^'):o[-1]+=' '+x;continue
        o.append(' '*(n//2)+x)
    t='\n'.join(o)
    for a,b in SHORT:t=re.sub(a,b,t)
    return t
def brief(t,f,lim=40):
    """長い関数の要約。行番号は「func 番地 120-260」でそのまま使える"""
    l=t.split('\n');C_={};S={};B_=[]
    for i,x in enumerate(l,1):
        for m in re.finditer(r'\b(F_[0-9a-f]{6})\(',x):
            if i>2:C_.setdefault(m[1],[]).append(i)
        for m in re.finditer(r'"(?:[^"\\]|\\.)*"|\bs_\w+',x):S.setdefault(m[0][:60],[]).append(i)
        if re.match(r' {0,2}(if|while|for|do|switch|case|return|else)\b',x):B_.append('%d:%s'%(i,x[:76]))
    ln=lambda v:','.join(map(str,v[:4]))+('…%d'%len(v) if len(v)>4 else '')
    o=['要約: %x 全 %d 行（%d 字）。本文は func %x 120-260 のように行で、全文は all'%(f,len(l),len(t),f),l[1]]
    cs=sorted(C_.items(),key=lambda x:(int(x[0][2:],16) not in NM and int(x[0][2:],16) not in L,x[1][0]))   # 名前か記録のある物を先に
    k=[c+(tag(a)[:50] if (a:=int(c[2:],16)) in NM or a in L else '')+' '+ln(v) for c,v in cs]
    o+=['呼ぶ関数 %d 個（行）: '%len(cs)+' / '.join(k[:lim])+(' … ほか %d'%(len(k)-lim) if len(k)>lim else '')]
    if S:o+=['文字列: '+' / '.join('%s %s'%(s,ln(v)) for s,v in list(S.items())[:lim])+(' … ほか %d'%(len(S)-lim) if len(S)>lim else '')]
    return '\n'.join(o+['外側の分岐 %d 個:'%len(B_)]+B_[:lim]+(['… ほか %d'%(len(B_)-lim)] if len(B_)>lim else []))
def main():
    if sys.argv[1:]==['info']:return info()
    if len(sys.argv)<3:sys.exit(__doc__)
    if sys.argv[1]=='feat':
        sys.modules['an']=sys.modules['__main__'];import feat;return feat.feat(sys.argv[2])
    if sys.argv[1] in('func','path','xref'):              # 番地を並べた時は 1 つずつ
        o=lambda x:x in('raw','all') or re.fullmatch(r'\d+-\d+',x);A=[x for x in sys.argv[2:] if not o(x)];rw=[x for x in sys.argv[2:] if o(x)];d=[A.pop()] if sys.argv[1]=='path' and len(A)>1 and len(A[-1])<3 else []
        if len(A)>1:
            for x in A:
                print('=== '+x)
                try:one([sys.argv[1],x]+d+rw)
                except ValueError as e:print('× '+str(e))
            return
    one(sys.argv[1:])
def one(v):
    c,v,r=v[0],v[1],v[2:];a=int(v,16) if re.fullmatch(r'(0x)?[0-9a-fA-F]+',v) else None
    if c in('func','path','xref') and(a is None or not B<=a<(SEG['end'] if c=='xref' else TEXT)):raise ValueError('%s はコードの番地ではない'%v)
    if c=='path':path(a,int(r[0]) if r else 3)
    elif c=='dis':n=next((x for x in r if x!='t'),'40');dis(a,int(n,16) if len(n)>4 else int(n),'t' in r)
    elif c=='func':
        f=own(a)
        if not F.get(f):print('この関数の C はまだ無い（decomp.sh で作る）。逆アセンブルを出す');i=bisect.bisect_right(K,f);return dis(f,min(K[i],f+0x300) if i<len(K) else f+0x100)
        n,s,e=F[f]
        with open(D+'/'+n,'rb') as h:h.seek(s);t=h.read(e-s).decode()
        if 'raw' not in r:
            t=thin(t)
            g=next((x for x in r if '-' in x),None)
            if g:i,j=map(int,g.split('-'));t='\n'.join(t.split('\n')[max(i,1)-1:j])
            elif 'all' not in r and t.count('\n')>=200:return print(brief(t,f))
        seen=set()
        def nm(m):                                        # 名前と実機の記録は、最初に出た所だけに付ける
            a=int(m[1],16)
            if a in seen or not tag(a):return m[0]
            seen.add(a);return m[0]+'/*%s*/'%tag(a).strip()
        print(re.sub(r'(?:FUN_00|F_)([0-9a-f]{6})\b',nm,t))
    elif c=='field':field(a,'r' in r)
    elif c=='xref':print('呼ぶ:',' '.join('%x(%x)'%(own(x),x) for x in C.get(a,[])),'\n参照:',' '.join('%x'%x+('(%x%s)'%(own(x),name(own(x))) if x<TEXT else '') for x in words(a)))
    elif c=='find':
        if a is not None and 5<=len(v)<=10 and a<1<<32:print('値:',' '.join('%x'%x for x in words(a)))
        for x in NM:
            if v.lower() in NM[x].lower():print('名前: %x%s'%(x,tag(x)))
        for e in('utf-8','utf-16le'):
            for m in list(re.finditer(re.escape(v.encode(e)),code))[:20]:
                if e!='utf-8':print(e,'%x'%(B+m.start()));continue
                s=m.start();inn=B+s<TEXT                       # 短い文字列は、使う関数のすぐ後ろ（.text の中）にある
                while s and(0x20<code[s-1]<0x7f if inn else code[s-1]):s-=1
                u=[own(B+s)] if inn else sorted({own(x) for x in words(B+s) if x<TEXT})
                print('%x "%s"'%(B+s,code[s:code.find(b'\0',s)][:60].decode('utf-8','replace')),'← '+' '.join('%x%s'%(x,name(x)) for x in u[:6]) if u else '')
    elif c=='starts':                                     # decomp.sh が使う
        ws=struct.unpack('<%dI'%((TEXT-B)//4),code[:(TEXT-B)//4*4]);bl={t for t,x in C.items() if any(w(y)>>24==0xeb for y in x)}
        open(v,'w').write(''.join('%x\n'%x for x in sorted(starts(ws,bl)) if x not in THUMB))
    elif c=='label':
        if a is not None and not r:return print('\n'.join('%x [%s] %s %s'%(a,x[1],x[0],x[2]) for x in L.get(a,[])) or '記録は無い')
        if len(r)<2 or r[0] not in ST:sys.exit(__doc__)
        csv.writer(open(LAB,'a',encoding='utf-8',newline=''),lineterminator='\n').writerow(['%06x'%a,r[1],r[0],' '.join(r[2:])])
    else:sys.exit(__doc__)
if __name__=='__main__':
    import signal;signal.signal(signal.SIGPIPE,signal.SIG_DFL)   # head で切ってもエラーを出さない
    try:main()
    except ValueError as e:sys.exit('× '+str(e))
