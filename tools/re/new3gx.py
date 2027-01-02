#!/usr/bin/env python3
"""共通部分だけの 3gx（A/template）から、ゲームの 3gx を作る。ゲームごとに書くのは menu.json と、動きのある項目の関数だけ
  new3gx.py new  <出力> <名前> <持ち主/リポジトリ|-> [タイトルID]   作る。ID のゲームを setup.sh してあれば、版の判定と、効いた AR コード（cheats/<ID>.txt）の項目も入る
  new3gx.py make <3gx のクローン>                                     menu.json を直した後に。A/template で直した共通部分も同時に入る
                    menu.json が無い 3gx（テンプレートより前の物）は、共通部分だけを新しくする
クローンの側で直してある共通部分は上書きせずに止まる（--force で上書き）。共通部分は A/template で直す
menu.json の menu = 項目の並び。{"folder":"名前","items":[…]} か、{"name":"…","note":"…"} に次のどれか 1 つ
  "patch":["2B5CA0=E24D301C",…]      ON で書き換え、OFF で戻す。元の命令は dec.bin から取り、実機で違えば何もしない
  "hook":{"at":"48DC88","cave":"792600","body":["E3A00000",…]}   at の命令を BL に替え、空き場所（cave。材料で 0 の所だけ）に置いた処理へ飛ばす。body は戻る命令で終わらせる
         処理か飛ぶ場所が 2 つ以上なら {"caves":{"6EB840":["E59FC008",…],…},"sites":["551E24=EA066685",…]}（sites は書き換える命令そのまま）
  "value":{"addr":"804C7C","type":"u32","min":0,"max":9999}   歯車で数字を入れ、ON の間その値にする。type = u8 u16 u32 float。"at":["A68"] でポインタの先。入れた数字は残る
          数字の代わりに "list":[["宝箱","1"],…]（番号は 16 進）か "list":"items.csv"（data/ に置く。番号16進,分類,名前,印,よみ,…）で、検索つきの一覧から選ぶ
  "func":"名前"                      毎フレーム呼ぶ関数を自分で書く。Sources/<好きな名前>.cpp の namespace SW に void 名前(MenuEntry *)。"gear":"名前" で歯車も。"ask":true を足すと、選ぶ（SetGearConfigured）まで A でも歯車の画面を開く
  "run":"名前"                       A を押した時に 1 回だけ呼ぶ関数（ON / OFF は無い）。書く場所と形は func と同じ
         func と run には "arg":数 を付けられる（同じ関数を番号違いで使う。関数の中では SW::Arg(entry)）
  func に "show":"名前" を足すと、作った時に 1 回呼ぶ（void 名前(MenuEntry *)。歯車で決める値を SetEntrySuffix(e, Cyan(値)) で名前の後ろに出す。歯車の関数からも同じ物を呼ぶ）
  "text":true                        文字だけ。選べない（区切り線など）
  どれにも "hotkeys":[["X+DPadUp","上へ"]] を付けられる（キーは CTRPF の Key の名前。"" なら決めずに、使う人が選ぶ）
title_id の隣に "also":["<ID>",…] = 中身の番地が同じ、別の版のゲーム（フォルダごとに同じ 3gx を入れる）
title_id の隣に "also":["<ID>",…] = 番地が同じ、別の版のゲーム。同じ 3gx を ID ごとのフォルダに入れる
menu の隣に "tick":["名前",…] を書くと、どの項目も OFF の時でも毎フレーム呼ぶ（void 名前(void)。本当に要る時だけ）"""
import glob,hashlib,json,os,re,shutil,struct,subprocess,sys
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.realpath(HERE+'/../..');T=ROOT+'/template';sys.path.insert(0,HERE)
GAME={'Sources/Menu.cpp','Includes/Plugin.hpp','menu.json','VERSION','Template.plgInfo'}                # ゲームごとの物（menu.json から作る物を含む）
SHELL={'Sources/main.cpp','Sources/GameItems.cpp','Includes/Cheats.hpp','.gitignore','.github/workflows/build.yml'}   # 骨組み。menu.json の無い 3gx には入れない
KEYS='A B X Y L R ZL ZR Start Select Up Down Left Right DPadUp DPadDown DPadLeft DPadRight CPadUp CPadDown CPadLeft CPadRight CStickUp CStickDown CStickLeft CStickRight'.split()
def die(m):sys.exit('× '+m)
def git(d,*c):return subprocess.run(['git','-C',d,'-c','core.quotePath=false',*c],capture_output=True,text=True).stdout
def rd(f):return open(f,'rb').read() if os.path.exists(f) else None
def wr(f,b):
    if rd(f)==b:return 0
    os.makedirs(os.path.dirname(f),exist_ok=True);open(f,'wb').write(b);return 1
def q(s):return '"%s"'%s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n')
def game(tid,version=None):
    """setup.sh したゲーム。今の対象と違えば None"""
    try:import an
    except (SystemExit,Exception):return None
    return an if an.SEG['id']==tid and version in(None,an.SEG['version']) else None
def word(J,a):
    an=game(J['title_id'],J.get('version'))
    if not an:die('patch と build_check には、%s 版%s の材料がいる（setup.sh）'%(J['title_id'] or '（title_id が空）',J.get('version')))
    if a%4 or not an.B<=a<an.SEG['rodata'][1]:die('%x は書き換えられる場所ではない（4 の倍数の、命令か固定の値）'%a)
    return an.w(a)
def draft(an):
    import ar
    a=next(a for a in range(an.B+(an.TEXT-an.B)*3//4&~3,an.TEXT,4) if an.w(a)>>24==0xeb and an.code.count(struct.pack('<I',an.w(a)))==1)   # 1 か所だけの bl。版が変わるとずれる
    M=[]
    for f,n,note,l in ar.read():
        W=ar.words([0,0,0,l]);w=[x for x in W if x[0]>>28==0];g={x[0]&0xfffffff for x in W if x[0]>>28==5}
        if not n.endswith(ar.BACK) and w and all(x[0]>>28 in(0,5,13) for x in W) and {x[0] for x in w}<=g:M.append({'name':ar.base(n),'note':note,'patch':['%X=%08X'%x for x in w]})
    return '%X=%08X'%(a,an.w(a)),M
def menu(J):
    """menu.json → Sources/Menu.cpp"""
    P=[];F=[];o=[];n=[0];used=[]
    def fn(x):
        if not re.fullmatch(r'[A-Za-z_]\w*',x):die('関数の名前ではない: '+x)
        if x not in F:F.append(x)
        return 'SW::'+x
    def item(e,par):
        n[0]+=1;i=n[0]
        if 'folder' in e:
            o.append('    MenuFolder *f%d = new MenuFolder(%s, %s);'%(i,q(e['folder']),q(e.get('note',''))))
            for x in e.get('items',[]):item(x,'*f%d'%i)
            o.append('    %s += f%d;'%(par,i));return
        k=[x for x in('patch','hook','value','func','run') if x in e]
        if e.get('text'):
            if k or not e.get('name'):die('text は name だけ: %s'%json.dumps(e,ensure_ascii=False)[:80])
            o.extend(['    MenuEntry *e%d = new MenuEntry(%s, %s);'%(i,q(e['name']),q(e.get('note',''))),'    e%d->CanBeSelected(false);'%i,'    %s += e%d;'%(par,i)]);return
        if len(k)!=1 or not e.get('name'):die('項目には name と、patch / hook / value / func / run のどれか 1 つが要る: %s'%json.dumps(e,ensure_ascii=False)[:80])
        nt=q(e.get('note',''))
        if k==['patch']:
            w=[[int(y,16) for y in x.split('=')] for x in e['patch']];P.append('static Patch p%d{{%s}};'%(i,', '.join('{0x%08X, 0x%08X, 0x%08X}'%(a,word(J,a),b) for a,b in w)));x='MakePatch(%s, p%d, %s)'%(q(e['name']),i,nt)
        elif k==['hook']:
            h=e['hook'];C=h.get('caves') or {h['cave']:h['body']};w=[];S=[]                       # caves + sites = 処理が複数、飛ぶ場所が複数
            for c,b in C.items():
                cv=int(c,16);b=[int(x,16) for x in b]
                if any(word(J,cv+4*n) for n in range(len(b))):die('%s: cave %x からの %d 語は空いていない'%(e['name'],cv,len(b)))
                if any(cv<x+4*l and x<cv+4*len(b) for x,l in used):die('%s: cave がほかの項目と重なる'%e['name'])
                used.append((cv,len(b)));w+=['{0x%08X, 0, 0x%08X, true}'%(cv+4*n,x) for n,x in enumerate(b)]
            S=[[int(y,16) for y in x.split('=')] for x in h['sites']] if 'sites' in h else [[int(h['at'],16),0xeb000000|(int(h['cave'],16)-int(h['at'],16)-8>>2)&0xffffff]]
            w+=['{0x%08X, 0x%08X, 0x%08X}'%(a,word(J,a),b) for a,b in S]
            P.append('static Patch p%d{{%s}};'%(i,', '.join(w)));x='MakePatch(%s, p%d, %s)'%(q(e['name']),i,nt)
        elif k==['value']:
            v=dict(e['value']);t=v.get('type','u32');L=v.get('list')
            if L:v={'min':0,'max':(1<<{'u8':8,'u16':16}.get(t,32))-1,**v};v.setdefault('default',int(L[0][1],16) if isinstance(L,list) else 0)
            if L and t=='float':die('%s: list は float では使えない'%e['name'])
            if t not in('u8','u16','u32','float') or not {'addr','min','max'}<=set(v):die('%s: value には addr、type（u8 u16 u32 float）、min、max が要る'%e['name'])
            if t!='float' and not 0<=v['min']<=v['max']<1<<{'u8':8,'u16':16,'u32':32}[t]:die('%s: min / max が %s に入らない'%(e['name'],t))
            P.append('static Value v%d{0x%08X, {%s}, %d, %s, %s, %s, %s, {%s}, %s};'%(i,int(v['addr'],16),', '.join('0x%X'%int(x,16) for x in v.get('at',[])),{'u8':1,'u16':2,'u32':4,'float':4}[t],'true' if t=='float' else 'false',*[repr(float(x)) for x in(v['min'],v['max'],v.get('default',v['max']))],', '.join('{%s, 0x%X}'%(q(a),int(b,16)) for a,b in L) if isinstance(L,list) else '',q(L) if isinstance(L,str) else 'nullptr'))
            x='MakeValue(%s, v%d, %s)'%(q(e['name']),i,q(e['note'] if 'note' in e else '' if L else '%s〜%s、%s'%(v['min'],v['max'],'小数も可' if t=='float' else '整数のみ')))
        elif k==['run']:x='new MenuEntry(%s, nullptr, %s, %s)'%(q(e['name']),fn(e['run']),nt)
        else:x='new MenuEntry(%s, %s%s, %s)'%(q(e['name']),fn(e['func']),', '+fn(e['gear']) if 'gear' in e else '',nt)
        if e.get('ask'):                                                      # 選ぶまで、A で gear の画面を開く（チェックの代わりに歯車が出る）
            if 'gear' not in e or k!=['func']:die('%s: ask は func と gear がある項目だけ'%e['name'])
            x='AsGearCheck(%s)'%x
        o.append('    MenuEntry *e%d = %s;'%(i,x))
        if 'arg' in e:
            if k[0] not in('func','run'):die('%s: arg は func と run だけ'%e['name'])
            o.append('    e%d->SetArg(reinterpret_cast<void *>(static_cast<u32>(%d)));'%(i,e['arg']))
        if 'show' in e:
            if k!=['func']:die('%s: show は func だけ'%e['name'])
            o.append('    %s(e%d);'%(fn(e['show']),i))
        for ks,d in e.get('hotkeys',[]):
            ks=ks.split('+') if ks else []                                    # '' = 決まったキー無し（持ち主が選ぶ）
            if set(ks)-set(KEYS):die('%s: 知らないキー %s（使える: %s）'%(e['name'],ks,' '.join(KEYS)))
            o.append('    e%d->Hotkeys += Hotkey(%s, %s);'%(i,' | '.join('Key::'+x for x in ks) or '0u',q(d)))
        o.append('    %s += e%d;'%(par,i))
    for e in J['menu']:item(e,'menu')
    TK=J.get('tick',[])
    if any(not re.fullmatch(r'[A-Za-z_]\w*',t) for t in TK):die('tick: 関数の名前ではない')
    o+=['    menu += %s;'%t for t in TK]
    return '// menu.json から作った物。ここは直さない（new3gx.py make で作り直される）\n#include "Cheats.hpp"\n\nnamespace SW {\n%s%s} // namespace SW\n\nusing namespace CTRPluginFramework;\nusing namespace SW;\n%s\nvoid AddGameMenu(PluginMenu &menu) {\n%s\n}\n'%(''.join('void %s(CTRPluginFramework::MenuEntry *entry);\n'%f for f in F),''.join('void %s(void);\n'%t for t in TK),'\n'.join(P),'\n'.join(o) or '    (void)menu;')
def own(out,J):
    """menu.json → ゲームごとの物"""
    name=J['name'];tid=J.get('title_id','')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):die('name は英数字（ファイルの名前になる）')
    also=J.get('also',[])
    for x in [tid]+also:
        if (x or also) and not re.fullmatch(r'0004000[0-9A-F]{9}',x):die('title_id の形が違う: '+x)
    if J.get('repo') and not re.fullmatch(r'[\w.-]+/[\w.-]+',J['repo']):die('repo は 持ち主/リポジトリ')
    ca,cv=[int(x,16) for x in J['build_check'].split('=')] if J.get('build_check') else(0,0)
    if ca and word(J,ca)!=cv:die('build_check が材料と合わない')
    about=J.get('about') or name
    return {'Sources/Menu.cpp':menu(J),'Includes/Plugin.hpp':'#pragma once\n// menu.json から作った物。ここは直さない\n#define PLUGIN_NAME %s\n#define PLUGIN_REPO %s\n#define PLUGIN_ABOUT %s\n#define PLUGIN_CHECK_ADDR 0x%08X\n#define PLUGIN_CHECK_CODE 0x%08X\n'%(q(name),q(J.get('repo','')),q(about),ca,cv),
      name+'.plgInfo':'Author: %s\n\nVersion: # Plugin version\n    Major: 1\n    Minor: 0\n    Revision: 0\n\nTargets: # 0 = どのゲームでも\n%s\nTitle: %s.3gx\n\nSummary: %s\n\nDescription: |\n  %s\n\nCompatibility: Any\n\nMemorySize: 5MiB\n'%((J.get('repo') or name).split('/')[0],''.join('    - 0x%s\n'%(x[8:] or '0') for x in [tid]+also),name,about,about)}
def make(out,force):
    out=os.path.abspath(out);J=json.loads(rd(out+'/menu.json')) if os.path.exists(out+'/menu.json') else None
    mine=own(out,J) if J else {}
    H=lambda b:hashlib.sha256(b).hexdigest()[:16];lock=out+'/.common.json';old=json.loads(rd(lock) or b'{}')
    fs=sorted({f for f in git(T,'ls-files','-co','--exclude-standard').splitlines() if os.path.exists(T+'/'+f)}-GAME)
    if not fs:die('%s が空'%T)
    if out!=T:
        new={f:rd(T+'/'+f) for f in fs if J or f not in SHELL}
        hand=[f for f in new if (b:=rd(out+'/'+f)) is not None and b!=new[f] and H(b)!=old.get(f)]
        if hand and not force:die('こちらで直してある共通部分が %d 個: %s\n  要る直しを A/template に入れてから make し直す（捨てるなら --force）'%(len(hand),' '.join(hand)))
        n=0
        for f,b in new.items():n+=wr(out+'/'+f,b);os.chmod(out+'/'+f,os.stat(T+'/'+f).st_mode)
        if not J and not os.path.exists(out+'/Includes/Plugin.hpp'):   # テンプレートより前の 3gx。名前は今の物から取る
            name=os.path.basename((glob.glob(out+'/*.plgInfo') or die('plgInfo が無い'))[0])[:-8];repo=re.search(r'[:/]([^/:]+/[^/]+?)(\.git)?/?$',git(out,'remote','get-url','origin').strip())
            n+=wr(out+'/Includes/Plugin.hpp',own('',{'name':name,'repo':repo[1] if repo else '','menu':[]})['Includes/Plugin.hpp'].encode())
        gone=[f for f in set(old)-set(new) if rd(out+'/'+f) is not None and H(rd(out+'/'+f))==old[f]]
        for f in gone:os.remove(out+'/'+f)
        wr(lock,json.dumps({f:H(b) for f,b in new.items()},indent=0).encode())
        print('共通部分 %d 個のうち、変えた %d、消した %d'%(len(new),n,len(gone)))
    if J:
        for f in glob.glob(out+'/*.plgInfo'):
            if os.path.basename(f) not in mine:os.remove(f)
        print('変わった: '+(' '.join(f for f,t in mine.items() if wr(out+'/'+f,t.encode())) or 'なし')+'\n次: bash A/tools/re/build.sh '+out)
def new(out,name,repo,tid=''):
    out=os.path.abspath(out)
    if os.path.isdir(out) and set(os.listdir(out))-{'.git','README.md','LICENSE'}:die(out+' は空ではない')
    an=game(tid) if tid else None;J={'name':name,'repo':'' if repo=='-' else repo,'title_id':tid.upper(),'about':name,'menu':[]}
    if an:J['version']=an.SEG['version'];J['build_check'],J['menu']=draft(an)
    own(out,J)                                            # 間違いがあれば、何も書かないうちに止まる
    wr(out+'/menu.json',(json.dumps(J,ensure_ascii=False,indent=1)+'\n').encode());wr(out+'/VERSION',b'v1.0.0\n');make(out,0)
    if not os.path.isdir(out+'/.git'):subprocess.run(['git','init','-q','-b','main',out],check=True)
    if J['repo']:
        from urllib.parse import urlencode
        o,n=repo.split('/');print('リポジトリがまだ無いなら、持ち主に開いてもらう（入力済み。緑のボタンを押すだけ）: https://github.com/new?'+urlencode(dict(owner=o,name=n,visibility='public',description=name+'.3gx')))
    if tid and not an:print('注意: %s の材料を setup.sh していないので、版の判定（build_check）と patch は入っていない'%tid)
if __name__=='__main__':
    v=[x for x in sys.argv[1:] if x!='--force']
    if v[:1]==['new'] and len(v) in(4,5):new(*v[1:])
    elif v[:1]==['make'] and len(v)==2:make(v[1],'--force' in sys.argv)
    else:sys.exit(__doc__)
