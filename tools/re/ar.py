#!/usr/bin/env python3
"""AR コードを作り、機械で確かめ、配信する。3DS では Mana.3gx の「GitHubからARコードを取り込む」で入る。
  ar.py probe 名前 42c580 [番地…]       そこを通ると上画面が約 1 秒緑になる（通るかの確認用）。並べると番地ごとに色が変わる（6 個まで）
  ar.py word  名前 635944=E320F000 …    命令や値を書き換える
  ar.py asm   名前 X.s 42c580=入口[:bl] … [key:MASK=番地:値]   処理を足す。空き場所は自動で選ぶ
  ar.py raw   名前 ファイル              自分で書いた AR コード
  ar.py keep  名前 [新しい名前]          テストが済んだ物を「テスト中」から出す   /   ar.py drop 名前
  ar.py check [名前]                    全部、または 1 つを確かめる   /   ar.py push   配信して届くまで待つ
足せる物: --note "何をすると何が起きるか"（3DS の説明に出る）  --push（確かめて通ったら、そのまま配信）
          --force（labels.csv で「通らない」「効果なし」の場所でも作る。raw の戻し方が作れない時も。理由を持ち主に言える時だけ）
元の命令は dec.bin から取る。「元に戻す」も自動で作る。前の版が入ったままでも、新しい版に入れ替わる。
asm の X.s: 「@ extern 名前 0x番地」でゲームの関数を使える。"""
import hashlib,os,re,struct,subprocess,sys,tempfile,time
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.realpath(HERE+'/../..');sys.path.insert(0,HERE)
from emu import Emu,GAME,SEG,BASE
from unicorn import UcError
from unicorn.arm_const import *
REPO=re.search(r'([^/:]+/[^/]+?)(\.git)?/?$',subprocess.run(['git','-C',ROOT,'remote','get-url','origin'],capture_output=True,text=True).stdout.strip() or '-/-')[1];REL='cheats/%s.txt'%SEG['id'];PATH=ROOT+'/'+REL
TEST,BACK='テスト中','を元に戻す';END='D2000000 00000000';WAIT=60;FILL=0x90202204   # 上画面の塗りつぶし。物理番地 0x10202204 | 1<<31（CTRPF と同じ）。頭のビットが無いと実機で落ちる
L=lambda a,b:'%08X %08X'%(a&0xffffffff,b&0xffffffff)
orig=lambda a:struct.unpack_from('<I',GAME,a-BASE)[0] if BASE<=a<=BASE+len(GAME)-4 else sys.exit('× %x はゲームのコードの外'%a)
HEX=re.compile(r'[0-9A-Fa-f]{8} [0-9A-Fa-f]{8}$')
def die(m):sys.exit('× '+m)
# ---- ファイル: [フォルダ, 名前, 説明, 行] の並び
def load(t):
    o=[];f='';e=None
    for n,l in enumerate(t.splitlines(),1):
        l=l.strip()
        if l.startswith('[++'):f=l[3:-1];e=None
        elif l=='[--]':f='';e=None
        elif l.startswith('['):
            if not l.endswith(']'):die('%d 行目: ] が無い: %s'%(n,l))
            e=[f,l[1:-1],'',[]];o.append(e)
        elif l.startswith('{') and l.endswith('}') and e:e[2]=l[1:-1]
        elif HEX.match(l):
            if not e:die('%d 行目: 名前の無いコード（プラグインは捨てる）: %s'%(n,l))
            e[3].append(l.upper())
        elif l:die('%d 行目: 読めない行（プラグインはここでコードを切る）: %s'%(n,l))
        else:e=None if e and e[3] else e
    return o
def dump(es):
    o=[];f=''
    for e in sorted(es,key=lambda e:e[0]!=TEST):          # テスト中を一番上に
        if e[0]!=f:
            if f:o.append('[--]')
            if e[0]:o.append('[++%s]'%e[0])
            f=e[0]
        o+=['[%s]'%e[1]]+(['{%s}'%e[2]] if e[2] else [])+e[3]
    return '\n'.join(o+(['[--]'] if f else []))+'\n'
read=lambda:load(open(PATH,encoding='utf-8').read()) if os.path.exists(PATH) else []
base=lambda n:re.sub(r' #\d+$','',n)
words=lambda e:[tuple(int(x,16) for x in l.split()) for l in e[3]]
# ---- プラグインと同じ動きで実行する（CTRPF の ARHandler::_Execute を写した物）
class AR:
    def __init__(s,e):
        s.e=e;s.out=[];s.miss=set()
        try:e.u.mem_map(FILL&~0xfff,0x1000)
        except UcError:pass
    def rd(s,a,n=4):
        try:return int.from_bytes(s.e.u.mem_read(a&0xffffffff,n),'little')
        except UcError:s.miss.add(a&0xffffffff);return None
    def wr(s,a,v,n=4):
        a&=0xffffffff
        try:s.e.u.mem_write(a,(v&(1<<8*n)-1).to_bytes(n,'little'));s.out.append((a,n))
        except UcError:s.miss.add(a)
    def run(s,ws,keys=0):
        s.O=[0,0];s.D=[0,0];s.o=s.d=0;c=[];i=0
        while i<len(ws):
            a,b=ws[i];t=a>>24;i+=1;x=[]
            if t>>4 in(0xc,0xd,0xf):l=a&0xffffff
            else:t&=0xf0;l=a&0xfffffff
            if t in(0xe0,0xfd,0xfe) or t==0xf0 and l==0xf00000:
                n=((l if t==0xfe else b)+7)//8;x=ws[i:i+n];i+=n
                if len(x)<n:die('データの行が足りない: %s'%L(a,b))
            c.append((t,l,b,x))
        s.ex(c,keys)
    def ex(s,c,keys):
        val=0;wait=False;n=0;i=0;M=0xffffffff
        while i<len(c):
            t,l,b,x=c[i];i+=1;A=l+s.O[s.o]
            if t==0xd2 and not b:wait=False;n=0;s.O[s.o]=s.D[s.d]=0;continue
            if wait:
                if t==0xd0 and not b:
                    n-=1;wait=n!=0
                if 0x30<=t<=0xa0:n+=1
                continue
            g=lambda:(l-1&1) if l else s.d
            if t in(0,0x10,0x20):s.wr(A,b,{0:4,0x10:2,0x20:1}[t])
            elif 0x30<=t<=0xa0:
                w=t<0x70;v=s.rd(A,4 if w else 2);val=val if v is None else v;p,q=(b,val) if w else (b&0xffff,val&~(b>>16)&0xffff)
                if not(p>q,p<q,p==q,p!=q)[(t-0x30>>4)%4]:n+=1;wait=True
            elif t==0xb0:
                v=s.rd(A);s.O[s.o]=s.O[s.o] if v is None else v
            elif t in(0xc0,0xc1,0xc2):
                k=1;j=i
                while j<len(c) and k:
                    if c[j][0]==0xd2 and not c[j][2]:break
                    k+=(0xc0<=c[j][0]<=0xc2)-(c[j][0]==0xd1);j+=1
                if k and j==len(c):break                  # 終わりの行が無いくり返しは動かない
                body=c[i:j-(k==0)];r=b if t==0xc0 else s.D[t-0xc1]
                if r>1<<20:die('くり返しが多すぎる: %d 回'%r)
                for _ in range(r):
                    if s.ex(body,keys):break
                i=j
            elif t==0xd0:
                if b==1:return True
            elif t==0xd3:s.O[l&1]=b
            elif t==0xdc:s.O[s.o]=s.O[s.o]+b&M
            elif t==0xd4:
                m=l&3
                if m:s.D[m-1]=s.D[m-1]+b+s.D[not(m-1)]&M
                else:s.D[s.d]=s.D[s.d]+b&M
            elif t==0xd5:s.D[g()]=b
            elif t in(0xd6,0xd7,0xd8):k={0xd6:4,0xd7:2,0xd8:1}[t];s.wr(b+s.O[s.o],s.D[g()],k);s.O[s.o]+=k
            elif t in(0xd9,0xda,0xdb):
                v=s.rd(b+s.O[s.o],{0xd9:4,0xda:2,0xdb:1}[t]);s.D[g()]=s.D[g()] if v is None else v
            elif t==0xdd:
                if keys&b!=b:wait=True;n+=1
            elif t==0xde:wait=True;n+=1
            elif t==0xdf:
                op,p=b>>16,b&1
                if l>1 or op>2:die('まだ確かめられない形: DF%06X %08X'%(l,b))
                if op==0:
                    if l==0:s.o=p
                    if l==1:s.d=p
                elif op==1 and l<2:(s.O,s.D)[l][not p]=(s.O,s.D)[l][p]
                elif op==2 and l==0:s.D[p]=s.O[p]
                elif op==2 and l==1:s.O[p]=s.D[p]
            elif t==0xe0:
                for k,v in enumerate(b''.join(struct.pack('<2I',*y) for y in x)[:b]):s.wr(A+k,v,1)
            elif t==0xf0 and l==0xf00000:
                q=s.e.alloc(b+64);s.e.w(q,*(v for y in x for v in y));r=s.e.alloc(16);s.e.w(r,*s.O,*s.D)
                for k in range(4):s.e.reg(4+k,r+4*k)
                s.e.call(q);v=[s.e.r(r+4*k) for k in range(4)];s.O,s.D=v[:2],v[2:]
            elif t in(0xf1,0xf2,0xf3):
                v=s.rd(A)
                if v is not None and(t!=0xf3 or b):s.wr(A,v+b if t==0xf1 else v*b if t==0xf2 else v//b)
            elif 0xf4<=t<=0xfb:
                v=s.D[s.d];s.D[s.d]={0xf4:v*b,0xf5:v//(b or 1),0xf6:v&b,0xf7:v|b,0xf8:v^b,0xf9:~v,0xfa:v<<(b&255) if b<32 else 0,0xfb:v>>(b&255)}[t]&M
            else:die('まだ確かめられない形: %02X%06X %08X（確かめずに使わない）'%(t,l,b))
def frames(e,entry,n=WAIT*2,keys=0):
    a=AR(e);w=words(entry)
    for _ in range(n):a.run(w,keys)
    return a
# ---- 元に戻す行: 5番地 今の値 / 0番地 元の値 / D2
def backs(e):
    w=words(e) if e else [];return [(w[i][0]&0xfffffff,w[i][1],w[i+1][1]) for i in range(0,len(w)-2,3) if w[i][0]>>28==5 and w[i+1][0]==w[i][0]&0xfffffff and w[i+2]==(0xd2000000,0)]
back=lambda bs:[l for a,v,o in bs for l in(L(0x50000000|a,v),L(a,o),END)]
def find(es,name,off=False):return next((e for e in es if base(e[1])==name+(BACK if off else '')),None)
def used(es):                                             # どれかのコードが書く場所と、その飛び先
    u=set();tail=lambda x:any(z<=x<(z+0xfff&~0xfff) for z in(SEG['text'][1],SEG['rodata'][1],SEG['end']))
    for e in es:
        w=words(e);i=0;u|={(x&~3)+k for y in w for x in y for k in(0,4) if tail(x)}   # コードの中の定数が指す場所も
        while i<len(w):
            a,b=w[i];i+=1;t=a>>28
            if t<3 or 3<=t<=0xa:u.add(a&0xffffffc)
            if a>>24 in(0xd6,0xd7,0xd8,0xd9):u.add(b&~3)
            if t==0xe:u|=set(range(a&0xffffffc,(a&0xfffffff)+b,4));i+=(b+7)//8
            if a==0xf0f00000:i+=(b+7)//8
            if t==5 and b>>25==0x75:                      # 前の版の飛び先。まだ動いているかもしれないので上書きしない
                q=(a&0xfffffff)+8+((b&0xffffff)-((b>>23&1)<<24))*4;u|=set(range(q-4,q+0x100,4)) if tail(q) else {q}
    return u
def space(es,n,data=False,no=()):                         # 各部分の後ろの、ページの余り。CTRPF は全部を実行できる設定にする
    z=lambda a:(a+0x1f&~0xf,a+0xfff&~0xfff);u=used(es)|set(no)
    for lo,hi in [z(SEG['end'])] if data else [z(SEG['text'][1]),z(SEG['end']),z(SEG['rodata'][1])]:
        for a in range(lo,hi-n,16):
            if all(x not in u for x in range(a-16,a+n+16,4)) and not any(GAME[a-BASE:a-BASE+n]):return a
    die('%d バイトの空き場所が無い。使わないコードを drop する'%n)
def spot(a,move=False):                                  # フックを置ける場所か。move = 元の命令を別の場所へ移す
    from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
    import an
    if a%4 or not SEG['text'][0]<=a<SEG['text'][1]:die('%x は命令の番地ではない'%a)
    if an.own(a) in an.THUMB:die('%x は Thumb の関数。フックは置けない。呼び出し元で試す'%a)
    for q in range(max(BASE,a-4104),min(a+4096,SEG['text'][1]),4):   # 命令ではなく、近くの ldr が読む定数か
        w=orig(q)
        if w>>25&7==2 and w>>16&15==15 and w>>20&1 and q+8+(w&0xfff if w>>23&1 else -(w&0xfff))==a:die('%x は命令ではなくデータ（%x が読む）'%(a,q))
    i=next(Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(GAME[a-BASE:a-BASE+4],a),None)
    if not i:die('%x は命令として読めない'%a)
    if move and(orig(a)>>28==15 or re.search(r'\bpc\b',i.op_str) and not re.match(r'(pop|ldm)',i.mnemonic)):die('%x の命令「%s %s」は pc を使うので移せない。1〜2 個となりの命令で試す'%(a,i.mnemonic,i.op_str))
def build(src,cave):
    with tempfile.TemporaryDirectory() as t:
        run=lambda *c:subprocess.run(c,check=True,capture_output=True,text=True).stdout
        ext=['--defsym=%s=%s'%tuple(l.split()[2:4]) for l in open(src,encoding='utf-8') if l.startswith('@ extern ')]
        try:
            run('clang','--target=armv6-none-eabi','-mfloat-abi=hard','-c',src,'-o',t+'/o');run('ld.lld','-e','0','-Ttext=%#x'%cave,*ext,t+'/o','-o',t+'/e')
        except subprocess.CalledProcessError as x:die('アセンブルできない:\n'+x.stderr)
        run('llvm-objcopy','-O','binary','-j','.text',t+'/e',t+'/b');b=open(t+'/b','rb').read();b+=bytes(-len(b)%4)
        return struct.unpack('<%dI'%(len(b)//4),b),{l.split()[2]:int(l.split()[0],16) for l in run('llvm-nm',t+'/e').splitlines() if len(l.split())==3}
def asm(es,src,hooks,keys=(),extra=()):
    n=len(build(src,0x100000)[0])*4+4;cave=space(es,n,no=extra);cnt=space(es,4,True,{*range(cave,cave+n,4),*extra});code,sy=build(src,cave+4)
    hs=[]
    for a,s,k in hooks:
        if s not in sy:die('%s に %s が無い'%(src,s))
        spot(a)
        hs.append((a,orig(a),(0xEB000000 if k else 0xEA000000)|(sy[s]-a-8>>2&0xffffff)))
    st=int(hashlib.sha256(struct.pack('<%dI'%len(code),*code)).hexdigest()[:7],16)|0xf0000000   # 先頭の印 = 今の版が書けたか
    g=[L(0x50000000|a,o) for a,o,_ in hs]
    on=g+[L(0x60000000|cave,st)]+[L(x,0) for x in extra]+[L(cave+4+4*i,w) for i,w in enumerate(code)]+[L(cnt,0),L(cave,st),END]
    on+=g+[L(0x50000000|cave,st),L(0xD9000000,cnt),L(0xD4000000,1),L(0xD6000000,cnt),END]        # 約 1 秒待つ（キャッシュ）
    on+=g+[L(0x50000000|cave,st),L(0x40000000|cnt,WAIT)]+[L(a,v) for a,_,v in hs]+[END]
    for m,a,v in keys:on+=[L(0x50000000|h,x) for h,_,x in hs]+[L(0xDD000000,m),L(a,v),END]
    return on,[(a,v,o) for a,o,v in hs],cave,sy
COL=[('緑',0x0100ff00),('赤',0x010000ff),('青',0x01ff0000),('黄',0x0100ffff),('紫',0x01ff00ff),('水色',0x01ffff00)]
def probe(es,A):
    m=len(A);hold=max(60,24*m);c=space(es,16+(8+4*m if m>1 else 4)+4,True);k=c+24 if m>1 else c+16;s=''   # k = 番地ごとの残り時間
    for n,a in enumerate(A):
        o=orig(a);spot(a,True)
        if o>>25&7==5:                                      # b / bl
            cc='eq ne cs cc mi pl vs vc hi ls ge lt gt le '.split(' ')[o>>28];i=' b%s%s T%d'%('l' if o>>24&1 else '',cc,n);s='@ extern T%d %#x\n'%(n,a+8+((o&0xffffff)-((o>>23&1)<<24))*4)+s
        else:i=' .word 0x%08x'%o
        s='@ extern B%d %#x\n'%(n,a+4)+s+'%shit%d:\n push {r0,r1}\n ldr r0,=%#x\n mov r1,#%d\n str r1,[r0]\n pop {r0,r1}\n%s\n b B%d\n .ltorg\n'%('' if n else '.arm\n.arch armv6k\n.fpu vfpv2\n.text\n',n,k+4*n,hold,i,n)
    if m==1:d='.arm\n.arch armv6k\n.text\n ldr r0,=%#x\n ldr r1,[r0]\n cmp r1,#0\n bxeq lr\n subs r1,r1,#1\n str r1,[r0]\n ldrne r1,=0x0100ff00\n ldr r0,=%#x\n str r1,[r0]\n bx lr\n .ltorg\n'%(k,FILL)
    else:d='''.arm
.arch armv6k
.text
 push {r4,r5,lr}
 ldr r0,=%#x            @ [0]=今の色 [1]=その色の残り [2…]=番地ごとの残り時間
 mov r1,#%d
 mov r2,#0
 add r3,r0,#8
1: ldr r4,[r3]
 cmp r4,#0
 subne r4,r4,#1
 strne r4,[r3]
 movne r2,#1
 add r3,r3,#4
 subs r1,r1,#1
 bne 1b
 cmp r2,#0
 popeq {r4,r5,pc}
 ldr r1,[r0]
 add r5,r0,#8
 ldr r3,[r5,r1,lsl #2]
 ldr r2,[r0,#4]
 cmp r3,#0
 cmpne r2,#0
 subne r2,r2,#1
 bne 3f
 mov r4,#%d
2: add r1,r1,#1         @ 次の、残りのある色へ
 cmp r1,#%d
 movge r1,#0
 ldr r3,[r5,r1,lsl #2]
 mov r2,#19
 cmp r3,#0
 bne 3f
 subs r4,r4,#1
 bne 2b
 mov r3,#0
 b 4f
3: str r1,[r0]
 str r2,[r0,#4]
 adr r3,5f
 ldr r3,[r3,r1,lsl #2]
4: ldr r0,=%#x
 str r3,[r0]
 pop {r4,r5,pc}
5: .word %s
 .ltorg
'''%(k-8,m,m,m,FILL,','.join('%#x'%v for _,v in COL[:m]))
    with tempfile.TemporaryDirectory() as t:
        open(t+'/p.s','w').write(s);open(t+'/d.s','w').write(d);on,bs,_,_=asm(es,t+'/p.s',[(a,'hit%d'%n,False) for n,a in enumerate(A)],extra=range(c,k+4*m+(4 if m==1 else 0),4));w=list(build(t+'/d.s',0x100000)[0])
    w+=[0]*(len(w)%2);return on+[L(0xF0F00000,len(w)*4)]+[L(*w[i:i+2]) for i in range(0,len(w),2)]+[END],bs,[(a,k+4*n,hold,COL[n][1]) for n,a in enumerate(A)]
def known(A,force):                                       # 実機の記録。だめだった場所へもう一度仕掛けない
    import an
    bad=[]
    for a in sorted(set(A)):
        f=an.own(a)
        for x in {a,f}:
            s=[v for v in an.L.get(x,[]) if v[1]!='未確認'][-1:]
            if not s or s[0][1]=='通る':continue
            m='%x%s は「%s」と記録がある: %s %s'%(a,'' if x==a else '（関数 %x）'%x,s[0][1],s[0][0],s[0][2])
            if x==a or s[0][1]=='通らない':bad.append(m)
            else:print('注意: '+m)
    if bad and not force:die('\n× '.join(bad)+'\n  別の場所を探す。場面が違うなど、今度は通る理由を言える時だけ --force')
    for m in bad:print('注意（--force）: '+m)
def put(es,name,on,bs,note):                              # テスト中へ入れる。前の版の戻し方を引き継ぐ
    a,b=find(es,name),find(es,name,True);note=note or(a[2] if a else '');old=[x for x in backs(b) if(x[0],x[1]) not in{(p,q) for p,q,_ in bs}]
    m=a and re.search(r' #(\d+)$',a[1]);n=int(m[1])+1 if m else 2 if a else 1
    new=[[TEST,'%s #%d'%(name,n),note,back(old)+on],[TEST,name+BACK,'元のコードを OFF にしてから、これを ON にします。',back(old+bs)]]
    return [e for e in es if e is not a and e is not b]+(new if bs else new[:1]),a
def same(e,a,n=4):return bytes(e.u.mem_read(a,n))==GAME[a-BASE:a-BASE+n]
def verify(es,name,bs=(),prev=None,hit=(),keys=0):
    x,off=find(es,name),find(es,name,True)
    if bs:                                                  # 新しく入れる / 前の版が残っている、の両方から
        for was in[None]+([prev] if prev else []):
            e=Emu()
            if was:frames(e,was,keys=keys)
            frames(e,x,keys=keys)
            for a,v,_ in bs:
                if e.r(a)!=v:die('%s: %x が %08x にならない（%s）'%(name,a,v,'前の版が残っている時' if was else '最初から'))
            e.w(FILL,0) if hit else None
            for a,c,hold,rgb in hit:
                sp=e.reg(13);e.u.mem_write(sp-0x400,bytes(0x800))
                for i in range(13):e.reg(i,sp)
                fl=e.u.reg_read(UC_ARM_REG_CPSR);e.u.emu_start(a,0,count=6)
                if e.r(c)!=hold:die('印が付かない')
                if [e.reg(i) for i in range(14)]!=[sp]*14 or e.u.reg_read(UC_ARM_REG_CPSR)!=fl:die('レジスタが壊れる')
                col=[]
                for _ in range(hold+2):frames(e,x,1);col.append(e.r(FILL))
                if col[:hold-1]!=[rgb]*(hold-1) or col[hold]:die('画面の色が変わらない／戻らない')
            if len(hit)>1:                                  # 同時に通ったら、全部の色が順に出る
                for _,c,hold,_ in hit:e.w(c,hold)
                col=[]
                for _ in range(hold+2):frames(e,x,1);col.append(e.r(FILL))
                if {v for *_,v in hit}-set(col) or col[hold]:die('同時に通った時、出ない色がある')
            frames(e,off)
            bad=[a for a,_,_ in bs if not same(e,a)]
            if bad:die('元に戻らない: '+' '.join('%x'%a for a in bad))
        return '命令 %d か所が入る。元に戻る。%s'%(len(bs),'前の版が残っていても入れ替わる。' if prev else '')
    e=Emu();r=frames(e,x);n=len({a for a,_ in r.out});return '%d か所に書く%s'%(n,'' if n else '（今は条件待ち。ゲーム中の値やポインタしだい）')+('　届かない番地 '+' '.join('%x'%a for a in sorted(r.miss)[:4]) if r.miss else '')
def save(es):
    t=dump(es)
    if len(t.encode())>256*1024:die('256KB を超えた（プラグインが受け取れない）')
    if load(t)!=sorted(es,key=lambda e:e[0]!=TEST):die('書いた物を読み直すと違う')
    open(PATH,'w',encoding='utf-8').write(t)
def push():
    g=lambda *c,d=ROOT:subprocess.run(['git','-C',d,*c],check=True,capture_output=True,text=True).stdout.strip()
    data=open(PATH,'rb').read();br=re.search(r'refs/heads/(\S+)',g('ls-remote','--symref','origin','HEAD'))[1];g('fetch','-q','origin',br);top=g('rev-parse','FETCH_HEAD')
    show=lambda f:subprocess.run(['git','-C',ROOT,'show',top+':'+f],capture_output=True).stdout
    now=show(REL);LAB='games/%s/labels.csv'%SEG['id'];old=show(LAB).decode().splitlines();lab=''.join(l+'\n' for l in dict.fromkeys(old+open(ROOT+'/'+LAB,encoding='utf-8').read().splitlines()))
    if now==data and lab==show(LAB).decode():print('配信済みと同じ');return
    hist={g('rev-parse',c+':'+REL) for c in g('log','--format=%H','HEAD',*(['refs/ar/last'] if subprocess.run(['git','-C',ROOT,'show-ref','-q','refs/ar/last']).returncode==0 else []),'--',REL).split()}
    if now and g('rev-parse',top+':'+REL) not in hist:die('配信中のファイルが、ここに無い変更を持っている。先に取り込む: git merge '+top[:8])
    with tempfile.TemporaryDirectory() as t:
        g('worktree','add','-q','--detach',t+'/w',top)
        try:
            os.makedirs(os.path.dirname(t+'/w/'+REL),exist_ok=True);open(t+'/w/'+REL,'wb').write(data);os.makedirs(os.path.dirname(t+'/w/'+LAB),exist_ok=True);open(t+'/w/'+LAB,'w',encoding='utf-8').write(lab);g('add',REL,LAB,d=t+'/w')
            n=[e[1] for e in read() if e[0]==TEST and BACK not in e[1]];g('commit','-qm','%s %s: %s'%(('ARコード',SEG['id'],'、'.join(n) or '更新') if now!=data else ('実機の記録',SEG['id'],'更新')),d=t+'/w');g('push','origin','HEAD:'+br,d=t+'/w');c=g('rev-parse','HEAD',d=t+'/w');g('update-ref','refs/ar/last',c)
        finally:g('worktree','remove','--force',t+'/w')
    if g('merge-base','HEAD',c)==g('rev-parse','HEAD') and {l.split()[-1] for l in g('status','--porcelain','-uall').splitlines()}<={REL,LAB}:   # 手元も同じ所まで進める
        for f in(REL,LAB):g('checkout','--',f) if g('ls-files',f) else os.path.exists(ROOT+'/'+f) and os.remove(ROOT+'/'+f)
        g('merge','-q','--ff-only',c)
    if now==data:print('実機の記録を保存した');return
    s=time.time()
    while time.time()-s<float(os.environ.get('AR_WAIT','120')):                                # プラグインと同じ URL、同じヘッダー
        r=subprocess.run(['curl','-s','-H','Accept: application/vnd.github.raw+json','-H','User-Agent: Mana-Plugin','https://api.github.com/repos/%s/contents/%s'%(REPO,REL)],capture_output=True).stdout
        if r==data:print('届いた（%d 秒）。3DS: Mana のメニュー → GitHubからARコードを取り込む → Action Replay の「%s」'%(time.time()-s,TEST));return
        time.sleep(3)
    print('push はできたが、まだ反映されていない。1 分ほど待ってから取り込む')
def main():
    v=sys.argv[1:];opt={};
    if '--push' in v:v.remove('--push');opt['p']=1
    if force:=('--force' in v):v.remove('--force')
    note=''
    if '--note' in v:i=v.index('--note');note=v[i+1].replace('\n','\\n');del v[i:i+2]
    if not v:sys.exit(__doc__)
    c,*r=v;es=read();h=lambda x:int(x,16)
    if c=='push':return push()
    if c=='check':
        for e in es:
            n=base(e[1])
            if n.endswith(BACK) or r and n!=r[0]:continue
            print('○',e[1],verify(es,n))
        return
    if not r:sys.exit(__doc__)
    name=r[0]
    if re.search(r'[\[\]{}\n]| #\d+$',name) or name.endswith(BACK) or re.match(r'[0-9A-Fa-f]{8} ',name):die('使えない名前')
    if c=='keep':
        a,b=find(es,name),find(es,name,True)
        if not a:die('%s は無い'%name)
        new=r[1] if len(r)>1 else name
        if any(e is not a and base(e[1])==new for e in es):die('%s はもうある'%new)
        f=next((e[0] for e in es if e[0]!=TEST),'');a[:2]=[f,new]
        if b:b[:2]=[f,new+BACK]
        save([e for e in es if e not in(a,b)]+[e for e in(a,b) if e]);print('「%s」へ移した'%(f or '一番上'))
    elif c=='drop':
        k=[e for e in es if e[1]!=name and base(e[1]) not in(name,name+BACK)]
        if len(k)==len(es):die('%s は無い'%name)
        save(k);print('消した。3DS で ON にした物は、ゲームを起動し直すまで残る')
    else:
        rest=[e for e in es];hit=();keys=0xffffffff if c=='raw' else 0
        if c=='probe':
            A=list(dict.fromkeys(map(h,r[1:])))
            if not 1<=len(A)<=len(COL):die('番地は 1〜%d 個'%len(COL))
            known(A,force);on,bs,hit=probe(rest,A);cs=' '.join('%s = %x'%(COL[n][0],a) for n,a in enumerate(A))
            note=note or('この場所（%s）を通ると、上画面が 1 秒ほど緑になります。ならなければ、通っていません。'%r[1] if len(A)==1 else '通った場所の色が上画面に出ます。いくつも通ると順に変わります。%s'%cs)
            if len(A)>1:print(cs)
        elif c=='word':
            bs=[(h(a),h(b),orig(h(a)) if h(a)-BASE<len(GAME)-3 else 0) for a,b in(x.split('=') for x in r[1:])]
            for a,b,o in bs:
                if a%4:die('%x: 番地は 4 の倍数で書く'%a)
                if not SEG['text'][0]<=a<SEG['rodata'][1]:die('%x は動いている間に変わる値。word は命令と固定の値だけ。raw で書く'%a)
                if b==o:die('%x はもともと %08x'%(a,o))
            on=[L(0x50000000|a,o) for a,_,o in bs]+[L(a,b) for a,b,_ in bs]+[END]
        elif c=='asm':
            hk=[x for x in r[2:] if not x.startswith('key:')];ks=[tuple(map(h,re.split('[=:]',x[4:]))) for x in r[2:] if x.startswith('key:')]
            on,bs,cave,sy=asm(rest,r[1],[(h(x.split('=')[0]),x.split('=')[1].split(':')[0],x.endswith(':bl')) for x in hk],ks);print('入れる場所 %x'%cave)
        elif c=='raw':
            on=[l.strip().upper() for l in open(r[1],encoding='utf-8') if l.strip()];[die('読めない行: '+l) for l in on if not HEX.match(l)]
            e=Emu();x=['','','',on];frames(e,x);frames(e,x,keys=keys);z=SEG['rodata'][1]-BASE;m=bytes(e.u.mem_read(BASE,z))   # 動かして、書き換わった命令を探す
            bs=[(BASE+i,struct.unpack_from('<I',m,i)[0],orig(BASE+i)) for p in range(0,z,4096) if m[p:p+4096]!=GAME[p:p+4096] for i in range(p,min(p+4096,z),4) if m[i:i+4]!=GAME[i:i+4]]
            left=sorted({a&0xffffffc for a,b in words(x) if a>>28<3 and BASE<=a&0xfffffff<BASE+z and orig(a&0xffffffc)!=b}-{a for a,_,_ in bs})
            if left:
                m='命令を書き換えるのに、条件が合わず確かめられない: %s。OFF にしても残り、次の版が入らない'%' '.join('%x'%a for a in left[:6])
                if not force:die(m+'。条件を外すか word で書く（承知の上なら --force）')
                print('注意（--force）: '+m)
        else:sys.exit(__doc__)
        if c!='probe':known([a for a,_,_ in bs],force)
        for e in rest:                                      # 同じ場所を書くほかのコード
            if base(e[1]) not in(name,name+BACK) and BACK not in e[1] and {a for a,_,_ in bs}&{a&0xfffffff for a,_ in words(e) if a>>28<3}:print('注意: 「%s」と同じ場所を書く。一緒に ON にできない'%e[1])
        es,prev=put(es,name,on,bs,note);print('○',find(es,name)[1],verify(es,name,bs,prev,hit,keys));save(es)
        if opt:push()
if __name__=='__main__':
    try:main()
    except subprocess.CalledProcessError as x:die('git: '+(x.stderr or '').strip()[-400:])
