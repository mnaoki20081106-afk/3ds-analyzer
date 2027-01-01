"""もう作った機能を 1 回で引く（an.py feat 名前）: ソースの行、仕掛ける番地と元の命令、実機の記録、メモの節、前の版。
記録は新しく作らない。プラグインのソース・メモ・git の履歴から、その場で集める"""
import glob,json,os,re,subprocess,struct
import an
def clone():
    """プラグインのクローン。最後にビルドした物、無ければ近くから game.json の plugin の名前で探す"""
    p=an.D+'/src'
    if os.path.isdir(p):return os.path.realpath(p)
    n=an.GAME.get('plugin','').split('/')[-1].lower();up=os.path.realpath(an.HERE+'/../../..')
    return next((d for d in glob.glob(up+'/*')+glob.glob(up+'/*/*') if n and os.path.basename(d).lower()==n and os.path.isdir(d)),None)
def feat(q,lim=24):
    R=clone()
    if not R:return print('プラグインのクローンが無い。%s を clone する'%an.GAME.get('plugin','（game.json の plugin）'))
    git=lambda *c:subprocess.run(['git','-C',R,*c],capture_output=True,text=True).stdout
    fs=[f for f in git('-c','core.quotePath=false','ls-files').splitlines() if re.search(r'\.(cpp|hpp|c|h|s)$',f) and not f.startswith(('ctrpf/','dist/'))]
    T={f:open(R+'/'+f,encoding='utf-8',errors='replace').read().split('\n') for f in fs}
    CO={m[1]:int(m[2],16) for l in T.values() for x in l if re.search(r'\bconst(expr)?\b.*\bu32\b',x) for m in re.finditer(r'(\w+)\s*=\s*(0x[0-9A-Fa-f]+)',x)}
    DEF={}                                                # 関数の名前 → ファイル、行
    for f,l in T.items():
        for i,x in enumerate(l):
            m=re.match(r'(?:static |inline )*[\w:<>\*& ]+?[ \*&](\w+)\([^;]*\)\s*(?:const )?\{',x)
            if m and x[0] not in ' /':DEF.setdefault(m[1],(f,i))
    VAR={}                                                # ファイルの中の変数・表（パッチの並びなど）→ 始まりと終わりの行
    for f,l in T.items():
        for i,x in enumerate(l):
            m=re.match(r'(?:static |const |constexpr |inline )*(?!return|using|namespace|extern|struct|class|enum|#)[\w:<>]+[ \*&]+(\w+)\s*(?:\[\w*\])?\s*(?:\(|\{|=|;)',x)
            if m and (f,i) not in DEF.values():
                j=i;n=0
                while j<min(len(l)-1,i+80):
                    y=re.sub(r'//.*','',l[j]);n+=y.count('{')+y.count('(')-y.count('}')-y.count(')')
                    if n<=0 and y.rstrip().endswith(';'):break
                    j+=1
                VAR.setdefault((f,m[1]),(i,j))
    def body(f,i):
        l=T[f];j=i
        while j<len(l)-1 and not(l[j].startswith('}') or j==i and l[j].rstrip().endswith('}')):j+=1
        return i,j
    use=[];seen=set()
    def visit(f,i,j,d=0):
        if(f,i) in seen:return
        seen.add((f,i));use.append((f,i,j))
        t='\n'.join(re.sub(r'//.*','',x) for x in T[f][i:j+1])
        for n in dict.fromkeys(re.findall(r'\b[A-Za-z]\w{2,}\b',t)):
            if (f,n) in VAR and d and d<4 and 'constexpr u32 '+n not in T[f][VAR[f,n][0]]:visit(f,*VAR[f,n],d+1)
            if n in DEF and d<2 and DEF[n]!=(f,i) and n not in('Toggle','MenuEntry','WithOption','WithHotkeys','Cyan','Relay','IsSupportedBuild','AllocHookCave','MakeBL','MakeB','MakePatchEntry','MakeHookEntry','SetEntrySuffix'):
                g,k=DEF[n]
                if g==f or d==0:visit(g,*body(g,k),d+1)
    hit=[(f,i) for f,l in T.items() for i,x in enumerate(l) if re.search(r'"[^"]*'+re.escape(q),x) and not x.lstrip().startswith('//')]
    for f,i in hit[:6]:
        j=i
        while j<len(T[f])-1 and j<i+12 and ';' not in T[f][j]:j+=1
        visit(f,i,j)
    if not hit:print('ソースのメニュー名に「%s」は無い'%q)
    A={}
    def scan(f,i,j):
        for k in range(i,j+1):
            x=re.sub(r'//.*','',T[f][k])
            for m in re.finditer(r'\b(0x[0-9A-Fa-f]{6,8})\b|\b(\w+)\b',x):
                a=int(m[1],16) if m[1] else CO.get(m[2])
                if a and a%4==0 and(an.B<=a<an.SEG['end'] or 0x8000000<=a<0x10000000):A.setdefault(a,(f,k+1,(T[f][k].split('//')[1:] or [''])[0].strip()[:60]))
    for f,i,j in use:
        print('%s:%d-%d  %s'%(f,i+1,j+1,T[f][i].strip()[:90]))
        scan(f,i,j)
    f=use[1][0] if len(use)>1 else ''                     # 仕掛けが別の所（毎フレームの処理など）にある時は、その機能のファイル全体から
    if use and not A and f and len(T[f])<500:print('この項目から直接たどれる番地は無い。%s 全体の番地を出す'%f);scan(f,0,len(T[f])-1)
    if A:
        from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
        cs=Cs(CS_ARCH_ARM,CS_MODE_ARM);print('番地（元の命令）:')
        for a,(f,k,c) in sorted(A.items(),key=lambda x:(x[1][0],x[1][1]))[:lim]:
            if a>=an.TEXT:print('  %x 値%s  %s:%d %s'%(a,'（ヒープ）' if a>=an.SEG['end'] else '',os.path.basename(f),k,c));continue
            i=next(cs.disasm(an.code[a-an.B:a-an.B+4],a),None);g=an.own(a)
            print('  %x %08x %s ＠%x%s%s  %s:%d %s'%(a,an.w(a),i and i.mnemonic+' '+i.op_str,g,an.name(g),an.tag(a).replace(an.name(a),'') or(an.tag(g).replace(an.name(g),'') if g!=a else ''),os.path.basename(f),k,c))
        if len(A)>lim:print('  … ほか %d'%(len(A)-lim))
    for f in sorted(glob.glob(R+'/docs/*.md')):            # メモは、見出しに出る節と、本文に出る節の行
        l=open(f,encoding='utf-8',errors='replace').read().split('\n');h=[i for i,x in enumerate(l) if re.match('#+ ',x)]+[len(l)]
        for a,b in zip(h,h[1:]):
            if any(q in x for x in l[a:b]):print('メモ docs/%s:%d-%d %s'%(os.path.basename(f),a+1,b,l[a][:60]))
    if use:
        f,i,j=use[-1] if len(use)>1 else use[0]
        print('前の版（%s。中身は git log -p）:\n'%f+git('log','-6','--format=  %h %ad %s','--date=short','--','%s'%f).rstrip())
