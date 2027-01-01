#!/usr/bin/env python3
"""材料を非公開の 3ds-workspace の Release に保存する（持ち主がファイルをくれた時。1 ファイル 95MB まで。大きい物はブラウザで置く URL を出す）
  put.py <タイトルID|-> <ファイル・フォルダ・zip>… [--title ゲームの名前] [--replace] [--dry]
ID が - なら extheader から決める。本体と更新データを一緒に渡すと（同じ名前のままでよい。別々のフォルダか zip）、更新データに exdeta. を自動で付ける。組と版が合わなければ送らない
もうある同じ中身は送らない。同じ名前で中身が違う物は --replace の時だけ入れ替える（前の物は消える。持ち主に聞いてから）"""
import hashlib,json,os,re,shutil,struct,subprocess,sys,tempfile,time,zipfile
H=os.path.dirname(os.path.abspath(__file__));MAX=95<<20;NEED=('code.bin','extheader.bin')
def die(m):sys.exit('× '+m)
def run(*c,**k):return subprocess.run(c,capture_output=True,text=True,**k)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        while b:=f.read(1<<20):h.update(b)
    return 'sha256:'+h.hexdigest()
def tid(p):
    b=open(p,'rb').read(0x208)
    if len(b)<0x208 or not re.match('0004000[0-9A-F]{9}$',t:='%016X'%struct.unpack_from('<Q',b,0x200)):die('%s は extheader ではない（暗号化されたまま？）'%p)
    return t
def release(ws,ID):
    r=run('gh','api','repos/%s/releases/tags/%s'%(ws,ID))
    if r.returncode and '404' not in r.stdout+r.stderr:die('Release を読めない: '+(r.stderr or r.stdout).strip()[-200:])
    return None if r.returncode else {a['name']:a.get('digest') for a in json.loads(r.stdout)['assets']}
def main(w):
    v=sys.argv[1:];fl={x for x in('--replace','--dry') if x in v};v=[x for x in v if x not in fl];title=None
    if '--title' in v:i=v.index('--title');title=v[i+1];del v[i:i+2]
    if len(v)<2:sys.exit(__doc__)
    ID=v[0].upper();groups=[]                             # フォルダごとに 1 組（本体と更新データは同じ名前で来る）
    for n,x in enumerate(v[1:]):
        if not os.path.exists(x):die('無い: '+x)
        if x.endswith('.zip') and not re.search(r'all\.c|ghidra',os.path.basename(x),re.I):
            zipfile.ZipFile(x).extractall(w+'/z%d'%n);x=w+'/z%d'%n
        if os.path.isdir(x):groups+=[[d+'/'+f for f in fs if f[0]!='.'] for d,_,fs in os.walk(x) if fs and '__MACOSX' not in d]
        else:
            g=next((g for g in groups if g and os.path.dirname(g[0])==os.path.dirname(x)),None)
            groups.append([x]) if g is None else g.append(x)
    out={};ids=set();ver=lambda g:next(((tid(f)[7]=='E',struct.unpack_from('<H',open(f,'rb').read(),0xe)[0]) for f in g if os.path.basename(f)=='extheader.bin'),None)
    vs=sorted({x for g in groups if (x:=ver(g))})         # 更新データは ID が本体と同じ事が多い。版の番号が大きい方
    if sum(ver(g) is not None for g in groups)>2 or len(vs)>2:die('extheader.bin が 3 つ以上ある。本体と更新データだけにする')
    if len(vs)==1 and vs[0][1] and not vs[0][0]:print('注意: 版が %d。更新データなら、名前の頭に exdeta. を付けて渡す'%vs[0][1])
    for g in groups:
        up='exdeta.' if (x:=ver(g)) and (x[0] or len(vs)==2 and x==vs[1]) else ''
        for f in g:
            if os.path.basename(f).endswith('extheader.bin'):t=tid(f);ids.add(t[:7]+'0'+t[8:])
        for f in g:
            n=os.path.basename(f);n=up+n if n in NEED else n
            if n in out and sha(out[n])!=sha(f):die('%s が 2 つあり、中身が違う: %s と %s'%(n,out[n],f))
            if not re.fullmatch(r'[A-Za-z0-9_.-]+',n) or n=='TITLE':die('ファイルの名前は英数字にする: '+n)
            out[n]=f
    if ID=='-':
        if len(ids)!=1:die('ID を決められない（%s）。ID を書く'%(' '.join(ids) or 'extheader が無い'))
        ID=ids.pop()
    if not re.fullmatch('0004000[0-9A-F]{9}',ID):die('タイトルIDの形が違う: '+ID)
    ID=ID[:7]+'0'+ID[8:]
    if ids-{ID}:die('材料は %s の物。%s ではない'%(' '.join(ids-{ID}),ID))
    for p in('','exdeta.'):                               # そろっている組は、本当に使えるか確かめる
        if all(p+n in out for n in NEED):
            d=w+'/c'+p;os.makedirs(d)
            for n in NEED:shutil.copy(out[p+n],d+'/'+p+n)
            r=run(sys.executable,H+'/prep.py',d,ID)
            if r.returncode:die('使えない: '+(r.stdout+r.stderr).strip()[-300:])
    o=run('git','-C',H,'remote','get-url','origin').stdout.strip();ws=os.environ.get('WORKSPACE_REPO') or re.search(r'([^/:]+)/[^/]+?/?$',o)[1]+'/3ds-workspace'
    p=run('gh','api','repos/'+ws,'-q','.private').stdout.strip()
    if p!='true':die('%s が非公開だと確かめられない（%s）。送らない'%(ws,p or '読めない。この会話に push で付ける'))
    now=release(ws,ID);have=now or {};big=[];send=[];ng=[]
    for n,f in sorted(out.items()):
        if have.get(n)==sha(f):print('もうある: '+n)
        elif n in have and '--replace' not in fl:ng.append(n)
        elif os.path.getsize(f)>MAX:big.append(n)
        else:send.append(n)
    if big:print('大きいので、ブラウザで置く: %s\n  https://github.com/%s/releases/%s'%(' '.join(big),ws,'new?tag='+ID if now is None else 'edit/'+ID))
    if ng:die('同じ名前で中身が違う: %s。入れ替えると前の物は消える。よければ --replace（何も送っていない）'%' '.join(ng))
    if not send:print('送る物は無い');return
    print('%s に送る: %s'%(ID,' '.join('%s（%.1f MB）'%(n,os.path.getsize(out[n])/1048576) for n in send)))
    if '--dry' in fl:return
    R=w+'/r';os.makedirs(R+'/files');os.makedirs(R+'/.github/workflows');g=lambda *c:subprocess.run(['git','-C',R,*c],check=True,capture_output=True,text=True)
    y=run('gh','api','repos/%s/contents/.github/workflows/save.yml'%ws,'-H','Accept: application/vnd.github.raw+json')
    if y.returncode or 'upload/' not in y.stdout:die('3ds-workspace に .github/workflows/save.yml が無い')
    open(R+'/.github/workflows/save.yml','w').write(y.stdout)
    for n in send:shutil.copy(out[n],R+'/files/'+n)
    if now is None:open(R+'/files/TITLE','w').write((title or ID)+'\n')
    url=os.environ.get('WORKSPACE_URL') or re.sub(r'[^/:]+/[^/]+?/?$',ws,o)
    try:
        g('init','-q');g('add','-A');g('-c','user.name=Claude','-c','user.email=noreply@anthropic.com','commit','-qm','Files for '+ID);g('push','-q',url,'+HEAD:refs/heads/upload/'+ID)
    except subprocess.CalledProcessError as x:die('push できない: '+x.stderr.strip()[-300:])
    for _ in range(36):
        time.sleep(float(os.environ.get('PUT_WAIT','5')));have=release(ws,ID) or {}
        if all(have.get(n)==sha(out[n]) for n in send):print('保存した（中身も一致）: https://github.com/%s/releases/tag/%s'%(ws,ID));return
    die('3 分待っても保存されない: https://github.com/%s/actions'%ws)
if __name__=='__main__':
    w=tempfile.mkdtemp(prefix='put')
    try:main(w)
    finally:shutil.rmtree(w,1)
