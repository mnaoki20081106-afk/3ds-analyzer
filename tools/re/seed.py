#!/usr/bin/env python3
"""配布されている AR コード集・3gx を、解析の種（番地、名前の候補、元の値）として読む。対象は最後に setup.sh したゲーム。
  seed.py 集.txt 何か.3gx … [--from "出典の URL や作者"] [--luma 13.1] [--ctrpf 0.7.4] [--list]
今の dec.bin と合うかを、元の命令（if の行、OFF のコード）で確かめる。合わなければ、ずれ量を探す。
書くのは報告と ~/re/current/seed.csv だけ。--write で、今の版に合った物を labels.csv（未確認）と names.csv（候補）へ足す"""
import collections,csv,math,os,re,struct,sys,types
import an
HERE=an.HERE;B,T,END=an.B,an.TEXT,an.SEG['end'];RO=an.SEG['data'][0]      # [B,RO) = 動いている間に変わらない
N=(RO-B)//4;W=struct.unpack('<%dI'%N,an.code[:N*4]);POS=collections.defaultdict(list)
for i,v in enumerate(W):POS[v].append(i)
OFF=re.compile(r'[\s:：_\-]*[(（\[]?(OFF|オフ|off|Off|を?元に戻す|を?戻す|解除)[)）\]]?\s*$')
def kind(a):
    return '空き場所' if T<=a<an.SEG['rodata'][0] or an.SEG['rodata'][1]<=a<RO else 'ゲーム本体' if B<=a<END else 'プラグイン内部' if 0x06000000<=a<0x08000000 else 'ハードウェア' if 0x10000000<=a<0x14000000 or 0x1e800000<=a<0x20000000 or 0x90000000<=a<0xa0000000 else '動的' if 0x08000000<=a<0x40000000 else '範囲外'
# ---- AR コード集
def parse(t):
    """行の形のゆれ（小文字、全角、区切り、コメント）をそろえる → [名前, [(a,b)]], 読めない行"""
    t=t.translate({**{0xFF10+i:48+i for i in range(10)},**{0xFF21+i:65+i for i in range(26)},0x3000:32});o=[];e=None;bad=0
    for l in t.replace('\ufeff','').splitlines():
        l=l.strip();m=re.fullmatch(r'(?:0x)?([0-9A-Fa-f]{8})[\s:,\-]*(?:0x)?([0-9A-Fa-f]{8})\s*(?:[#;/].*)?',l)
        if m:
            if not e:e=['（名前なし）',[]];o.append(e)
            e[1].append((int(m[1],16),int(m[2],16)))
        elif re.match(r'\[(\+\+|--)',l) or not l or l[0] in '{#;/':continue
        elif re.match(r'[0-9A-Fa-f]{8}\b',l):bad+=1
        else:e=[re.sub(r'^\[(.*)\]$',r'\1',l).strip(),[]];o.append(e)
    return [e for e in o if e[1]],bad
def walk(ws):
    """(種類 w/g, 番地, 値, 大きさ, ポインタ経由か)。条件は全部通ったとして、オフセットだけを追う"""
    i=0;base=0;ptr=False
    while i<len(ws):
        a,b=ws[i];i+=1;t=a>>28;A=(a&0xfffffff)+(base if not ptr else 0)
        if t<3:yield 'w',A,b,(4,2,1)[t],ptr
        elif t==5:yield 'g',A,b,4,ptr
        elif t==9 and not b>>16:yield 'g',A,b&0xffff,2,ptr
        elif t==0xB:ptr=True;yield 'p',A,0,4,False
        elif t==0xE:
            n=(b+7)//8;d=[x for y in ws[i:i+n] for x in y][:(b+3)//4];i+=n
            for k,v in enumerate(d):yield 'w',A+4*k,v,4,ptr
        elif t==0xD:
            s=a>>24
            if s==0xD3:base,ptr=b,False
            elif s==0xDC and not ptr:base=base+b&0xffffffff
            elif s==0xD2:base,ptr=0,False
            elif s in(0xD6,0xD7,0xD8):yield 'w',b+(0 if ptr else base)&0xffffffff,None,4,ptr
        elif t==0xF:
            s=a>>24
            if s in(0xF1,0xF2,0xF3):yield 'w',(a&0xffffff)+(0 if ptr else base),None,4,ptr
            elif s in(0xFD,0xFE) or a==0xF0F00000:i+=((b if s!=0xFE else a&0xffffff)+7)//8
at=lambda a:W[(a-B)//4] if B<=a<RO and a%4==0 else None
def ar(path):
    es,bad=parse(open(path,encoding='utf-8',errors='replace').read());R=[];off={}
    for n,ws in es:                                       # OFF のコードが書く値 = 元の値
        if OFF.search(n):
            for k,a,v,z,p in walk(ws):
                if k=='w' and not p and z==4 and v is not None:off.setdefault((OFF.sub('',n),a),v)
    for n,ws in es:
        ev=list(walk(ws));g={(a,v) for k,a,v,z,p in ev if k=='g' and z==4 and not p and B<=a<RO};r=OFF.search(n)
        w=list(dict.fromkeys((a,p) for k,a,v,z,p in ev if k=='w'))
        o={a:off.get((OFF.sub('',n),a)) for a,p in w if not p};new={a for k,a,v,z,p in ev if k=='w' and not p and z==4 and off.get((OFF.sub('',n),a))!=v}
        g|={(a,v) for a,v in o.items() if v is not None and B<=a<RO and(r or a in new)}
        if not r:R.append(dict(name=n,guard=g,addr=[(a,'動的' if p else kind(a)) for a,p in w],orig=o,via='ARコード'))
    return R,dict(形='AR コード集',件数=len(es),読めない行=bad,版='')
# ---- 3gx: 動かしてメニューを作らせ、項目ごとに、関数と設定が指すゲームの番地を集める
def gx(path):
    sys.path.insert(0,HERE+'/../preview');import preview as pv
    from run3gx import EXE,HEAP
    c=pv.Cutter(types.SimpleNamespace(plugin=path,font=None,title_id=int(an.SEG['id'],16),verbose=False,open='SELECT'));r,m=c.r,c.m;d=open(path,'rb').read()
    b0=EXE+0x100 if EXE%0x1000==0 else EXE;cs,=struct.unpack_from('<I',d,0x64);n=(EXE+r.exe_size-b0)//4;M=struct.unpack('<%dI'%n,r.rd(b0,n*4));tn=cs//4
    rd=lambda a,k:struct.unpack('<%dI'%k,r.rd(a,4*k)) if b0<=a<b0+4*(n-k) or HEAP<=a<HEAP+r.heap_size-4*k else ()
    bl=lambda i:b0+4*i+8+4*((M[i]&0xffffff)-((M[i]>>23&1)<<24))
    st={bl(i) for i in range(tn) if M[i]>>24==0xeb}|{b0+4*i for i in range(1,tn) if M[i]&0xffff4000==0xe92d4000 and(M[i-1]>>28!=0xe or M[i-1]==0xe12fff1e or M[i-1]&0xffff8000==0xe8bd8000 or M[i-1]>>24==0xea)};st=sorted(x for x in st if b0<=x<b0+4*tn)
    import bisect
    good=lambda v:B<=v<END and v%4==0 and v&0xfff
    memo={}
    def scan(f):                                          # 関数 1 つ: 定数と、呼ぶ関数
        if f in memo:return memo[f]
        i=(f-b0)//4;j=bisect.bisect_right(st,f);e=(st[j]-b0)//4 if j<len(st) else tn;L=[];C=[]
        for k in range(i,min(e,i+2000)):
            v=M[k]
            if v>>24==0xeb or v>>24==0xea:
                x=bl(k);C+=[x] if b0<=x<b0+4*tn and not b0+4*i<=x<b0+4*e else []
            elif v&0x0f7f0000==0x051f0000:
                q=k+2+(1 if v>>23&1 else -1)*(v&0xfff)//4
                if 0<=q<n:L.append(M[q])
        memo[f]=L,C;return memo[f]
    def obj(p,d,seen,out,k=10):                           # データ: パッチの表など
        if p in seen or d>3:return
        seen.add(p)
        for v in rd(p,k):
            if good(v):out.append(v)
            elif v%4==0 and(b0+4*tn<=v<b0+4*n or HEAP<=v<HEAP+r.heap_size):obj(v,d+1,seen,out,k)
    def grab(f,arg):
        out=[];seen=set();so=set();q=[(f,0)]
        while q:
            x,d=q.pop(0)
            if x in seen or not b0<=x<b0+4*tn:continue
            seen.add(x);L,C=scan(x)
            for v in L:
                if good(v):out.append(v)
                elif d<2 and v%4==0 and b0+4*tn<=v<b0+4*n:obj(v,2,so,out,6)
            if d<2:q+=[(y,d+1) for y in C]
        if arg:obj(arg,1,so,out)
        return list(dict.fromkeys(out))
    G=[]
    def each(n,path=()):
        for k in n.get('items',()):
            nm=re.sub(r'\x1b...|\x18','',k['name'],flags=re.S)
            if k['type']=='folder':each(k,(*path,nm));continue
            fs=[x for x in(r.r32(k['at']+m.GAME),r.r32(k['at']+m.FUNC)) if x];own=[r.r32(k['at']+o) for o in range(m.EFLAGS,m.EFLAGS+72,4)]
            a=[]
            for f in fs:a+=grab(f,0)
            for v in own:
                if v%4==0 and HEAP<=v<HEAP+r.heap_size and v!=k['at'] and r.r32(v)!=v:
                    t=[];obj(v,2,{k['at']},t,6);a+=t if len(t)<=12 else []
            G.append((re.sub(r' ?[(（][^()（）]*[)）]$','',nm),list(dict.fromkeys(a)),' > '.join(path)))
    each(m.tree());cnt=collections.Counter(a for _,l,_ in G for a in set(l));lim=max(4,len(G)//25)
    R=[dict(name=nm,guard=set(),addr=[(a,kind(a)) for a in l if cnt[a]<=lim],orig={},via='3gx') for nm,l,_ in G];fn=[a for e in R for a,_ in e['addr'] if B<=a<T]
    v=struct.unpack_from('<I',d,8)[0];hit=sum(a in an.F for a in set(fn))
    return R,dict(形='3gx',件数=len(G),読めない行=0,版='%d.%d.%d'%(v>>24,v>>16&255,v>>8&255),始まり=(hit,len(set(fn))))
# ---- 今の版と合うか、ずれているか
def shifts(E,reach=0x80000):
    """合わない (番地,値) から、ずれ量を探す → {ずれ量: 支える (番地,値)}。違う番地・違う値の 2 つ以上が同じ量で合う物だけ。
    偶然で合う見込みは、値の珍しさ（ビット）から決める。試すずれ量は 2^18 通りなので、近くに固まっていれば 24、離れていれば 38 ビットを超える物"""
    V=collections.defaultdict(set);bits=lambda g:sum(math.log2(N/len(POS[v])) for v in {v for _,v in g})
    for a,v in E:
        for i in POS.get(v,()) if len(POS.get(v,()))<=8000 else ():
            s=B+4*i-a
            if s and abs(s)<=reach:V[s].add((a,v))
    S={}
    for s,g in V.items():
        if len(g)<2 or len({v for _,v in g})<2:continue
        if bits(g)>=38:S[s]=g;continue
        k=set()
        for a,v in g:                                     # 近くの組だけ
            c={x for x in g if abs(x[0]-a)<=0x400}
            if len({v for _,v in c})>1 and len(c)>1 and bits(c)>=24:k|=c
        if k:S[s]=k
    return S
def judge(R):
    G={x for e in R for x in e['guard']};bad={x for x in G if at(x[0])!=x[1]};S=shifts(bad) if bad else {}
    fix={}                                                # (番地,値) → ずれ量。支えが一番多い量が 1 つに決まる時だけ
    for x in bad:
        c=sorted((len(g),s) for s,g in S.items() if x in g)
        if c and(len(c)<2 or c[-1][0]>c[-2][0]):fix[x]=c[-1][1]
    top=collections.Counter(fix.values()).most_common(1);whole=top and top[0][1]>=3 and top[0][1]>=.8*len(bad) and top[0][0]   # 全体が同じ量だけずれている
    for e in R:
        g=e['guard'];own={a:fix.get((a,v)) for a,v in g}
        if not g:e['ok']='確かめる行が無い';e['shift']={}
        elif all(at(a)==v for a,v in g):e['ok']='合う';e['shift']={}
        elif whole and all(at(a+whole)==v for a,v in g):e['ok']='ずれを直した';e['shift']={a:whole for a,_ in e['addr']}
        else:
            e['shift']={a:own[a] for a,_ in e['addr'] if own.get(a)};e['ok']='一部だけずれを直した' if e['shift'] else '合わない'
    return S,G-bad,bad
def main():
    v=sys.argv[1:];op={}
    for k in('--from','--luma','--ctrpf'):
        if k in v:i=v.index(k);op[k]=v[i+1];del v[i:i+2]
    fl={x for x in v if x[:2]=='--'};v=[x for x in v if x[:2]!='--']
    if not v or fl-{'--write','--list'}:sys.exit(__doc__)
    rows=[]
    for p in v:
        R,I=(gx if open(p,'rb').read(4)==b'3GX$' else ar)(p);S,ok,bad=judge(R)
        if I['形']=='3gx':                                 # 元の値は 3gx に残らない。版が同じなら、関数を呼ぶ・差し替える番地が、今の関数の始まりに当たる
            h,m=I['始まり'];pr=len(an.K)/((T-B)/4);same=m>=10 and h>=5 and h>4*pr*m+3
            for e in R:
                if e['addr']:e['ok']='版は合う見込み' if same else '版が違う見込み'
        C=collections.Counter(e['ok'].split('（')[0] for e in R)
        src=op.get('--from',os.path.basename(p));ver='Luma %s / CTRPF %s / プラグイン %s'%(op.get('--luma','不明'),op.get('--ctrpf','不明'),I['版'] or 'なし')
        print('== %s（%s、%s）'%(os.path.basename(p),I['形'],ver));print('読めた %d 件（OFF を除いて %d）、読めない行 %d'%(I['件数'],len(R),I['読めない行']))
        K=collections.Counter(k for e in R for _,k in e['addr']);print('番地: '+'、'.join('%s %d'%x for x in K.most_common()))
        if '始まり' in I:print('版の見当: コードの番地 %d 個のうち %d 個が、今の関数の始まりに当たる（版が違えば約 %d 個）'%(m,h,round(pr*m)))
        print('今の版（%s 版%d）と: '%(an.SEG['source'],an.SEG['version'])+'、'.join('%s %d'%x for x in C.most_common())+'。元の値 %d 個のうち合う %d'%(len(ok|bad),len(ok)))
        for s,g in sorted(S.items(),key=lambda x:-len(x[1]))[:5]:print('  ずれ %+#x: %d 個の番地で合う（%s）'%(s,len({a for a,_ in g}),' '.join('%x'%a for a,_ in sorted(g)[:4])))
        n=f=new=0
        for e in R:
            for a,k in e['addr']:
                a0=a;s=e['shift'].get(a,0);a+=s
                if k not in('ゲーム本体','空き場所') or kind(a)!='ゲーム本体':continue
                st=e['ok'] if not e['ok'].endswith('ずれを直した') or s else '合わない';o=an.own(a) if B<=a<T else None;n+=1;f+=o is not None;new+=o is not None and o not in an.NM
                rows.append(['%06x'%a,e['name'],I['形'],src,ver,st,e['orig'].get(a0) and '%08x'%e['orig'][a0] or '','%06x'%o if o else '',an.NM.get(o,'') if o else '','%06x'%a0 if s else '','%+#x'%s if s else ''])
        print('ゲーム本体の番地 %d 個、関数に当たった %d（まだ名前の無い関数 %d）'%(n,f,new))
    with open(an.D+'/seed.csv','w',encoding='utf-8',newline='') as h:csv.writer(h,lineterminator='\n').writerows([['addr','name','形','出典','版','照合','元の値','関数','関数の名前','元の番地','ずれ量']]+rows)
    print('一覧: %s/seed.csv'%an.D)
    if '--list' in fl:
        for r in rows[:200]:print(' ',r[0],r[7] and '＠'+r[7]+(' 「%s」'%r[8] if r[8] else ''),r[1],r[5])
    take=[r for r in rows if 'ずれを直した' in r[5] or r[5] in('合う','版は合う見込み')];print('取り込める: 番地 %d 個、関数 %d 個'%(len({r[0] for r in take}),len({r[7] for r in take if r[7]})))
    if '--write' not in fl:return print('まだ何も書いていない。--write で labels.csv（未確認）と names.csv（候補）へ足す')
    if an.GAME.get('version') not in(None,an.SEG['version']):sys.exit('× 記録は版 %s の物。今の版と違うので足さない'%an.GAME['version'])
    done=set(an.L);n=m=0;fn=set(an.NM)
    with open(an.LAB,'a',encoding='utf-8',newline='') as h,open(an.NP,'a',encoding='utf-8',newline='') as q:
        if q.tell()==0:q.write('addr,name,from\n')
        for r in take:
            a=int(r[0],16)
            if a in done:continue
            done.add(a);n+=1;csv.writer(h,lineterminator='\n').writerow([r[0],r[1],'未確認','%s由来（%s）%s%s%s'%(r[2],r[3],r[4],' 元の値 '+r[6] if r[6] else '',' 元の番地 %s ずれ %s'%(r[9],r[10]) if r[9] else '')])
            if r[7] and int(r[7],16) not in fn:fn.add(int(r[7],16));m+=1;csv.writer(q,lineterminator='\n').writerow([r[7],r[1]+' の仕掛け先','候補:'+r[2]])
    print('labels.csv に %d 件（未確認）、names.csv に候補 %d 件を足した'%(n,m))
if __name__=='__main__':main()
