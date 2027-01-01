#!/usr/bin/env python3
"""3gx のビルドから配信までを、確かめながら 1 回で進める。対象は最後に setup.sh したゲーム（GAME=<ID> で変えられる）。
  ship.py check   <クローン> [前.txt]       ビルド → 配信中の版（か 前.txt）とメニューを比べる → 全項目の ON / OFF（onoff.py）→ 説明文の点検。作った一覧は ~/re/current/menu.txt
  ship.py release <クローン> "更新内容"     次の番号でビルドして確かめ、配信の用意をする（どこにも送らない）。--push で配信し、届くまで待つ
  ship.py back    <クローン> v1.0.167       問題が出た時: その版のソースを次の番号でビルドし直す（3DS は新しい番号しか受け取らない）。--push は同じ
--push は、持ち主が「配信して」と言った時だけ。クローンの中身は変えない（別の場所で作る）。--force = × があっても進める"""
import difflib,glob,json,os,re,shutil,subprocess,sys,tempfile,time,urllib.request
HERE=os.path.dirname(os.path.abspath(__file__));HOME=os.environ.get('RE_HOME',os.path.expanduser('~/re'))
D=os.path.realpath(os.path.join(HOME,os.environ.get('GAME','current')));sys.path.insert(0,HERE+'/../preview');import lint
def die(m):sys.exit('× '+m)
def run(*c,d=None,env={}):
    r=subprocess.run(c,cwd=d,capture_output=True,text=True,env={**os.environ,**env})
    if r.returncode:die('%s\n%s'%(' '.join(c[:4]),(r.stdout+r.stderr).strip()[-1500:]))
    return r.stdout.strip()
def menu(plugin,out):                                     # メニューの一覧（約 4 秒）
    return subprocess.Popen([sys.executable,HERE+'/../preview/preview.py',plugin,'--title-id',ID,'--list'],stdout=open(out,'w',encoding='utf-8'),stderr=subprocess.PIPE,text=True,env={**os.environ,'PYTHONPATH':HOME+'/lib'}),out
def text(p):
    e=p[0].communicate()[1]
    if p[0].returncode:os.remove(p[1]);die('メニューを読めない: '+e[-400:])
    return open(p[1],encoding='utf-8').read()
def onoff(plugin):                                        # 全項目の ON → OFF（約 3 秒。menu と同時に動く）
    return subprocess.Popen([sys.executable,HERE+'/onoff.py','--3gx',plugin],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
def worse(p,q,f):
    """前の版から増えた問題。前の版の結果は f に取っておく"""
    o,e=p.communicate()
    if p.returncode:print('ON / OFF は調べられなかった: '+(e.strip().splitlines() or ['?'])[-1][:200]);return 0
    if q:
        a,_=q.communicate()
        if not q.returncode:open(f,'w',encoding='utf-8').write(a)
    was=set(open(f,encoding='utf-8').read().splitlines()) if os.path.exists(f) else set()
    x=[l for l in o.splitlines()[1:] if l[0] in '×？' and l not in was]
    print('ON / OFF: '+o.splitlines()[0]+('。前の版から増えた問題:\n'+'\n'.join(x[:20]) if x else '。前の版から増えた問題なし'));return any(l[0]=='×' for l in x)
def latest(R):
    f=R+'/dist/latest';return json.load(open(f,encoding='utf-8'))['tag_name'] if os.path.exists(f) else None
def build(src,v='dev',keep=False):
    o=run('bash',HERE+'/build.sh',src,env={'V':v,**({} if keep else {'NOSRC':'1'})});p=glob.glob(D+'/build/*.3gx')
    if len(p)!=1:die('3gx が 1 つではない: %s'%p)
    bad=[l for l in o.splitlines() if 'warning' in l.lower()]
    run(sys.executable,HERE+'/../check_3gx.py',p[0],env={'PYTHONPATH':HOME+'/lib'});return p[0],bad
def compare(new,R,old=None,quiet=False):                              # 変わったか、× があるか
    t=latest(R);now=menu(new,D+'/menu.txt.new');q=glob.glob(R+'/dist/%s/*.3gx'%t);onf=D+'/onoff.%s.%d.txt'%(t,os.path.getmtime(HERE+'/onoff.py'));x=onoff(new);y=onoff(q[0]) if q and not os.path.exists(onf) else None
    if old:was=open(old,encoding='utf-8').read();what=old
    else:
        what='配信中の '+str(t);f=D+'/menu.%s.txt'%t;q=glob.glob(R+'/dist/%s/*.3gx'%t)
        p=None if os.path.exists(f) or not q else menu(q[0],f)
        was=text(p) if p else open(f,encoding='utf-8').read() if os.path.exists(f) else ''
    n=text(now);bad=worse(x,y,onf);os.replace(D+'/menu.txt.new',D+'/menu.txt')
    ver=lambda s:re.sub(r'(バージョン: ).*',r'\1',s)            # 番号だけの違いは数えない
    d=[l for l in difflib.unified_diff(ver(was).splitlines(),ver(n).splitlines(),lineterm='',n=0) if l[:2] not in('--','++','@@')]
    if not d:print('メニュー: %s と同じ。プレビューは作らなくてよい'%what);return bad
    print('メニュー: %s から %d 行変わった（-前 +後）'%(what,len(d)));k=12 if quiet else 60;print('\n'.join(d[:k])+('\n… ほか %d 行（~/re/current/menu.txt）'%(len(d)-k) if len(d)>k else ''))
    names=lambda s:[re.sub(r' ?[(（][^()（）]*[)）]$','',x[0]) for x in lint.parse(s)]
    if was and names(was)!=names(n):print('注意: 項目の名前・順番・増減が変わった。ON の状態などが 1 回消えるゲームなら持ち主に伝える（game.json の facts）')
    if quiet:return bad
    print('見せる時は references/preview.md');return lint.report(lint.parse(n),lint.parse(was) if was else ()) or bad
def release(R,notes,src,push,force):
    g=lambda *c,d=R:run('git','-C',d,*c)
    br=re.search(r'refs/heads/(\S+)',g('ls-remote','--symref','origin','HEAD'))[1];g('fetch','-q','origin',br);top=g('rev-parse','FETCH_HEAD')
    if not src:
        if g('status','--porcelain','-uno'):die('コミットしていない変更がある')
        src=g('rev-parse','HEAD')
        if subprocess.run(['git','-C',R,'merge-base','--is-ancestor',top,src]).returncode:die('配信中の %s に、ここに無い変更がある。先に取り込む: git merge FETCH_HEAD'%br)
        base=src
    else:base=top                                         # 戻す時: 履歴は今のまま、中身だけ前の版のソースから作る
    w=tempfile.mkdtemp(prefix='ship');made=[]
    def tree(n,c):
        g('worktree','add','-q','--detach',w+'/'+n,c);made.append(w+'/'+n);return w+'/'+n
    try:
        T=tree('t',base);S=T if src==base else tree('s',src);old=latest(T)
        n=[int(x) for x in re.findall(r'\d+',old or 'v1.0.0')];tag='v%s'%'.'.join(map(str,n[:-1]+[n[-1]+1]))
        open(T+'/VERSION','w').write(tag+'\n')
        new,warn=build(S,tag);print('%s → %s をビルドした（%d バイト）'%(old,tag,os.path.getsize(new)))
        if compare(new,T,quiet=src!=base) and not force:die('× がある。直すか、承知の上なら --force')
        shutil.copy(new,T);u=glob.glob(D+'/build/ext/updater.bin')
        if u:os.makedirs(T+'/ext',exist_ok=True);shutil.copy(u[0],T+'/ext/')
        run(sys.executable,T+'/tools/publish.py',notes,d=T)
        g('add','VERSION','dist',d=T)
        if os.path.exists(T+'/.gitignore'):                # .gitignore の例外に頼らず、配る物が全部入ったか
            miss=[f for f in glob.glob(T+'/dist/%s/*'%tag) if not g('ls-files',os.path.relpath(f,T),d=T)]
            if miss:die('コミットに入らない: %s'%miss)
        g('commit','-qm',tag,d=T);h=g('rev-parse','HEAD',d=T);g('update-ref','refs/ship/'+tag,h)
        if not push:print('用意だけした（refs/ship/%s）。送っていない。配信は --push を付けて、もう一度'%tag);return
        g('push','origin','HEAD:refs/heads/'+br,d=T)
    finally:
        for x in made:subprocess.run(['git','-C',R,'worktree','remove','--force',x],capture_output=True)
        shutil.rmtree(w,1)
    if g('rev-parse','HEAD')==base and not g('status','--porcelain','-uno'):g('merge','-q','--ff-only',h)   # 手元も同じ所まで
    o=re.search(r'([^/:]+/[^/]+?)(\.git)?/?$',g('remote','get-url','origin'))[1];s=time.time();want=g('show',h+':dist/latest')
    while time.time()-s<float(os.environ.get('SHIP_WAIT','360')):     # 3DS と同じ URL
        try:
            if urllib.request.urlopen('https://raw.githubusercontent.com/%s/HEAD/dist/latest'%o,timeout=10).read().decode().strip()==want:return print('%s が届いた（%d 秒）。3DS: 設定 → 3gxを更新'%(tag,time.time()-s))
        except OSError:pass
        time.sleep(5)
    print('%s を push した。まだ反映されていない（5 分ほどかかることがある）'%tag)
def main():
    global ID
    v=[x for x in sys.argv[1:] if x not in('--push','--force')];push,force='--push' in sys.argv,'--force' in sys.argv
    if len(v)<2:sys.exit(__doc__)
    ID=json.load(open(D+'/seg.json'))['id'];R=run('git','-C',v[1],'rev-parse','--show-toplevel')
    if v[0]=='check':
        new,warn=build(R,keep=True);print('ビルドできた（%d バイト、警告 %d）'%(os.path.getsize(new),len(warn)));sys.exit(compare(new,R,*v[2:3]))
    if len(v)<3:sys.exit(__doc__)
    if v[0]=='release':return release(R,v[2],None,push,force)
    if v[0]=='back':
        c=run('git','-C',R,'log','--format=%H','-G','^'+re.escape(v[2])+'$','--','VERSION').splitlines()
        c=[x for x in c if run('git','-C',R,'show',x+':VERSION')==v[2]]
        if not c:die('%s のコミットが見つからない（浅い clone なら git fetch --unshallow）'%v[2])
        return release(R,'%s の中身に戻した'%v[2],c[-1],push,True)
    sys.exit(__doc__)
if __name__=='__main__':main()
