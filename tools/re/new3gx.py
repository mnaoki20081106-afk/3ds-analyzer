#!/usr/bin/env python3
"""新しいゲームの 3gx を、もう動いている 3gx の共通部分から作る。ゲームごとに書くのは menu.json と、動きのある項目の関数だけ。対象は最後に setup.sh したゲーム。
  new3gx.py draft <名前> <持ち主/リポジトリ>          menu.json の下書きを出す（cheats/<ID>.txt にある、命令を書き換えるコードを項目にする）
  new3gx.py make  <元のクローン> <出力> [menu.json]   作る。もうある時は、共通部分と Sources/Menu.cpp だけ新しくする（元の 3gx で直した事が入る）
元 = Snackworld.3gx のクローン。共通部分はそこが唯一の置き場で、ここには写しを持たない。出力の側で共通部分を直していたら、上書きせずに止まる（--force で上書き）
menu.json の項目: {"folder":"名前","items":[…]} か、{"name":…,"note":…} に次のどれか 1 つ
  "patch":["2B5CA0=E24D301C",…]                          ON で書き換え、OFF で戻す。元の命令は dec.bin から取り、違う版では何もしない
  "value":{"addr":"804C7C","type":"u32","min":0,"max":9999}   数字を歯車で入れて、ON の間その値にする（type = u8 u16 u32 float。"at":["A68"] でポインタの先）
  "func":"名前"                                          自分で書く。Sources/<好きな名前>.cpp に void 名前(CTRPluginFramework::MenuEntry *) を置く"""
import hashlib,json,os,re,struct,subprocess,sys
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.realpath(HERE+'/../..');sys.path.insert(0,HERE)
COMMON=['3gx.ld','Makefile','.gitignore','.github/workflows/build.yml','lib/','ctrpf/','dict/','tools/ext/','tools/ci/','tools/publish.py','THIRD_PARTY_ideaCTRPF_LICENSE','THIRD_PARTY_mozc_dictionary_LICENSE','Sources/debug/',
 *['Sources/%s.cpp'%x for x in('Updater','KeyboardSettings','CtrpfData','ThemeColors','MenuStyle','FolderIcon','Patch')],*['Includes/%s.hpp'%x for x in('Updater','KeyboardSettings','CtrpfData','ThemeColors','MenuStyle','FolderIcon','Patch','RootCAs')],
 'Includes/csvc.h','Includes/types.h','Includes/curl/',*['Sources/editor/'+x for x in('Ui.cpp','Ui.hpp','SpritePack.cpp','SpritePack.hpp','HeapRoom.hpp')]]
def die(m):sys.exit('× '+m)
def git(d,*c):return subprocess.run(['git','-C',d,*c],capture_output=True,text=True).stdout
def q(s):return '"%s"'%s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n')
def word(a):
    import an
    if not an.B<=a<an.RO_END or a%4:die('%x は書き換えられる場所ではない（4 の倍数の、命令か固定の値）'%a)
    return an.w(a)
def draft(name,repo):
    import an,ar
    chk=next(a for a in range(an.B+(an.TEXT-an.B)*3//4&~3,an.TEXT,4) if an.w(a)>>24==0xeb and an.code.count(struct.pack('<I',an.w(a)))==1)   # この版だけの bl。版が違えば必ず変わる
    M=[]
    for f,n,note,l in ar.read():
        if n.endswith(ar.BACK):continue
        w=[(a,b) for a,b in ar.words([0,0,0,l]) if a>>28==0];g={a&0xfffffff for a,b in ar.words([0,0,0,l]) if a>>28==5}
        if w and all(a>>28 in(0,5,13) for a,_ in ar.words([0,0,0,l])) and {a for a,_ in w}<=g:M.append({'name':ar.base(n),'note':note,'patch':['%X=%08X'%x for x in w]})
    print(json.dumps({'name':name,'repo':repo,'title_id':an.SEG['id'],'version':an.SEG['version'],'build_check':'%X=%08X'%(chk,an.w(chk)),'about':name+' 用','menu':M},ensure_ascii=False,indent=1))
def menu(J):
    """menu.json → Sources/Menu.cpp"""
    P=[];F=[];o=[];n=[0]
    def item(e,par):
        n[0]+=1;i=n[0]
        if 'folder' in e:
            o.append('    MenuFolder *f%d = new MenuFolder(%s);'%(i,q(e['folder'])))
            for x in e.get('items',[]):item(x,'*f%d'%i)
            o.append('    %s += f%d;'%(par,i));return
        k=[x for x in('patch','value','func') if x in e]
        if len(k)!=1 or not e.get('name'):die('項目には name と、patch / value / func のどれか 1 つが要る: %s'%json.dumps(e,ensure_ascii=False)[:80])
        nt=q(e.get('note',''))
        if k==['patch']:
            w=[[int(y,16) for y in x.split('=')] for x in e['patch']];P.append('static Patch p%d{{%s}};'%(i,', '.join('{0x%08X, 0x%08X, 0x%08X}'%(a,word(a),b) for a,b in w)))
            o.append('    %s += MakePatch(%s, p%d, %s);'%(par,q(e['name']),i,nt))
        elif k==['value']:
            v=e['value'];t=v.get('type','u32')
            if t not in('u8','u16','u32','float') or 'min' not in v or 'max' not in v:die('%s: value には type（u8 u16 u32 float）、min、max が要る'%e['name'])
            lim=q(e.get('note') or '%s〜%s、%s'%(v['min'],v['max'],'小数も可' if t=='float' else '整数のみ'))
            P.append('static Value v%d{0x%08X, {%s}, %d, %s, %s, %s, %s};'%(i,int(v['addr'],16),', '.join('0x%X'%int(x,16) for x in v.get('at',[])),{'u8':1,'u16':2,'u32':4,'float':4}[t],'true' if t=='float' else 'false',*[repr(float(x)) for x in(v['min'],v['max'],v.get('default',v['max']))]))
            o.append('    %s += MakeValue(%s, v%d, %s);'%(par,q(e['name']),i,lim))
        else:
            if e['func'] not in F:F.append(e['func'])
            o.append('    %s += new MenuEntry(%s, SW::%s, %s);'%(par,q(e['name']),e['func'],nt))
    for e in J['menu']:item(e,'menu')
    return '// menu.json から作った物。ここは直さない（new3gx.py make で作り直される）\n#include "Cheats.hpp"\n\nnamespace SW {\n%s} // namespace SW\n\nusing namespace CTRPluginFramework;\nusing namespace SW;\n%s\nvoid AddGameMenu(PluginMenu &menu) {\n%s\n}\n'%(''.join('void %s(CTRPluginFramework::MenuEntry *entry);\n'%f for f in F),'\n'.join(P),'\n'.join(o) or '    (void)menu;')
CHEATS=r'''#pragma once
// ゲームの項目で使う物。中身は GameItems.cpp
#include <CTRPluginFramework.hpp>
#include <string>
#include <vector>
#include "MenuStyle.hpp"

namespace SW {
using CTRPluginFramework::MenuEntry;
bool IsSupportedBuild(void);                                    // 作った時と同じ版か。違えば何もしない
void SetEntrySuffix(MenuEntry *entry, const std::string &suffix); // 名前の後ろに今の設定値
std::string Cyan(const std::string &t);
struct PatchWord { u32 addr, orig, now; };
struct Patch { std::vector<PatchWord> words; bool on = false; };
struct Value { u32 addr; std::vector<u32> at; int size; bool real; double min, max, v; };
MenuEntry *MakePatch(const std::string &name, Patch &patch, const std::string &note);
MenuEntry *MakeValue(const std::string &name, Value &value, const std::string &note);
}
'''
ITEMS=r'''// 命令の書き換えと、値の固定。元の命令が違えば何もしない
#include "Cheats.hpp"

namespace SW {
using namespace CTRPluginFramework;

bool IsSupportedBuild(void) {
    static int ok = -1;
    u32 v = 0;
    if (ok < 0) ok = Process::Read32(@CHECK@, v) && v == @CHECKV@;
    return ok == 1;
}

std::string Cyan(const std::string &t) { return (Color(0x66, 0xD9, 0xFF) << t) + "\x18"; }

void SetEntrySuffix(MenuEntry *entry, const std::string &suffix) {
    std::string n = entry->Name();
    const size_t p = n.rfind(" (");
    if (p != std::string::npos) n.erase(p);
    entry->Name() = n + " (" + suffix + ")";
}

static void PatchTick(MenuEntry *entry) {
    Patch &p = *static_cast<Patch *>(entry->GetArg());
    if (!IsSupportedBuild() || entry->IsActivated() == p.on) return;
    if (!p.on)
        for (const PatchWord &w : p.words) {          // 全部が元のままの時だけ
            u32 v = 0;
            if (!Process::Read32(w.addr, v) || v != w.orig) {
                OSD::Notify("Different code here. Turned off", Color::Red);
                entry->Disable();
                return;
            }
        }
    p.on = !p.on;
    for (const PatchWord &w : p.words) Process::Patch(w.addr, p.on ? w.now : w.orig);
}

MenuEntry *MakePatch(const std::string &name, Patch &patch, const std::string &note) {
    MenuEntry *e = new MenuEntry(name, PatchTick, note);
    e->SetArg(&patch);
    return e;
}

static std::string Show(const Value &v) {
    return v.real ? Utils::Format("%.2f", v.v) : Utils::Format("%lu", static_cast<unsigned long>(v.v));
}

static void ValueTick(MenuEntry *entry) {
    const Value &v = *static_cast<Value *>(entry->GetArg());
    if (!entry->IsActivated() || !IsSupportedBuild()) return;
    u32 a = v.addr;
    for (u32 off : v.at)                              // ポインタの道
        if (!Process::Read32(a, a) || a == 0) return;
        else a += off;
    if (!Process::CheckAddress(a)) return;
    if (v.real) Process::WriteFloat(a, static_cast<float>(v.v));
    else if (v.size == 1) Process::Write8(a, static_cast<u8>(v.v));
    else if (v.size == 2) Process::Write16(a, static_cast<u16>(v.v));
    else Process::Write32(a, static_cast<u32>(v.v));
}

static void ValueMenu(MenuEntry *entry) {
    Value &v = *static_cast<Value *>(entry->GetArg());
    const std::string title = Show({0, {}, 4, v.real, 0, 0, v.min}) + "〜" + Show({0, {}, 4, v.real, 0, 0, v.max});
    Keyboard kb(title);
    double d = v.v;
    if (v.real) {
        float f = static_cast<float>(v.v);
        if (kb.Open(f, f) < 0) return;
        d = f;
    } else {
        u32 n = static_cast<u32>(v.v);
        kb.IsHexadecimal(false);
        if (kb.Open(n, n) < 0) return;
        d = n;
    }
    v.v = d < v.min ? v.min : d > v.max ? v.max : d;
    SetEntrySuffix(entry, Show(v));
    SetGearConfigured(entry);
}

MenuEntry *MakeValue(const std::string &name, Value &value, const std::string &note) {
    MenuEntry *e = AsGearCheck(new MenuEntry(name, ValueTick, ValueMenu, note));
    e->SetArg(&value);
    SetEntrySuffix(e, Show(value));
    return e;
}
} // namespace SW
'''
MAIN=r'''#include <3ds.h>
#include <CTRPluginFramework.hpp>
#include "Cheats.hpp"
#include "CtrpfData.hpp"
#include "DebugTools.hpp"
#include "KeyboardSettings.hpp"
#include "ThemeColors.hpp"
#include "Updater.hpp"

void AddGameMenu(CTRPluginFramework::PluginMenu &menu);   // Menu.cpp（menu.json から作る）

namespace CTRPluginFramework {
using namespace SW;
void PatchProcess(FwkSettings &) {}
static void OnProcessEvent(Process::Event event) {
    if (event == Process::Event::EXIT) Updater::Shutdown();
}

static void InitMenu(PluginMenu &menu) {
    menu += CreateSearchField("チートを検索", "");
    AddGameMenu(menu);
    MenuFolder *debug = new MenuFolder("解析");
    *debug += new MenuEntry("アドレス監視", nullptr, dbg::AddressMonitorMenu);
    *debug += new MenuEntry("ブレークポイント管理", nullptr, dbg::BreakpointMenu);
    *debug += new MenuEntry("ウォッチポイント管理", nullptr, dbg::WatchpointMenu, "同時に2つまで");
    *debug += new MenuEntry("電卓", nullptr, dbg::CalculatorMenu);
    menu += debug;
    MenuFolder *settings = new MenuFolder("設定");
    *settings += new MenuEntry("3gxを更新", nullptr, Updater::Run, std::string("今のバージョン: ") + PLUGIN_VERSION);
    *settings += MakeKeyboardFolder();
    *settings += MakeThemeFolder();       // 必ず最後（CtrpfData の「並びの指紋」に入れていないため）
    menu += settings;
}

int main(void) {
    CtrpfData::InstallAbortGuard();
    LoadThemeColors();
    PluginMenu *menu = new PluginMenu(@NAME@, 1, 0, 0, std::string(@ABOUT@) + "\nバージョン: " + PLUGIN_VERSION);
    menu->SynchronizeWithFrame(true);
    menu->OnNewFrame = [](Time) { ThemeTick(); };
    menu->ShowWelcomeMessage(false);
    if (!IsSupportedBuild()) OSD::Notify("Unsupported game version", Color::Red);
    InitMenu(*menu);
    dbg::AddressMonitorInit();
    dbg::WatchpointInit();
    dbg::BreakpointInit(*menu);
    CtrpfData::ForgetIfMenuChanged(*menu);
    Process::SetProcessEventCallback(OnProcessEvent);
    menu->Run();
    delete menu;
    return 0;
}
}
'''
def make(src,out,mj,force):
    import an;an.RO_END=an.SEG['rodata'][1]
    J=json.load(open(mj or out+'/menu.json',encoding='utf-8'));name,repo,tid=J['name'],J['repo'],J['title_id']
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):die('name は英数字（ファイルの名前になる）')
    if tid!=an.SEG['id'] or J['version']!=an.SEG['version']:die('menu.json は %s 版%s の物。今の対象は %s 版%s'%(tid,J['version'],an.SEG['id'],an.SEG['version']))
    ca,cv=[int(x,16) for x in J['build_check'].split('=')]
    if word(ca)!=cv:die('build_check が今の版と合わない')
    def sub(b):                                           # 元のゲームの名前だけを置き換える
        for x,y in(('mnaoki20081106-afk/Snackworld.3gx',repo),('00040000001C1800',tid),('Snackworld',name)):b=b.replace(x.encode(),y.encode())
        return b.replace(b"for f in sorted(os.listdir(at('data', 'jara')))]",b"for f in (sorted(os.listdir(at('data', 'jara'))) if os.path.isdir(at('data', 'jara')) else [])]")
    fs=[f for f in git(src,'-c','core.quotePath=false','ls-files').splitlines() if any(f==c or c[-1]=='/' and f.startswith(c) for c in COMMON)]
    miss=[c for c in COMMON if not any(f==c or c[-1]=='/' and f.startswith(c) for f in fs)]
    if miss:die('元のクローンに無い: '+' '.join(miss))
    new={}
    for f in fs:
        b=open(src+'/'+f,'rb').read();new[f]=b if b'\0' in b[:4096] or f.startswith(('lib/','dict/')) else sub(b)
    lock=out+'/.common.json';H=lambda b:hashlib.sha256(b).hexdigest()[:16];old=json.load(open(lock)) if os.path.exists(lock) else {'files':{}}
    if os.path.exists(out) and os.listdir(out) and not os.path.exists(lock) and set(os.listdir(out))-{'menu.json','.git','README.md'}:die('%s は new3gx.py で作った物ではない'%out)
    rd=lambda f:open(out+'/'+f,'rb').read() if os.path.exists(out+'/'+f) else None
    hand=[f for f in new if (b:=rd(f)) is not None and b!=new[f] and H(b)!=old['files'].get(f)]
    if hand and not force:die('共通部分をこちらで直している: %s\n  元の 3gx で直してから make し直す（捨てるなら --force）'%' '.join(hand[:8]))
    new['Sources/Menu.cpp']=menu(J).encode()
    once={'menu.json':json.dumps(J,ensure_ascii=False,indent=1)+'\n','VERSION':'v1.0.0\n','Sources/main.cpp':MAIN.replace('@NAME@',q(name)).replace('@ABOUT@',q(J.get('about',name))),'Includes/Cheats.hpp':CHEATS,
          'Sources/GameItems.cpp':ITEMS.replace('@CHECK@','0x%08X'%ca).replace('@CHECKV@','0x%08X'%cv),name+'.plgInfo':open(src+'/Snackworld.plgInfo',encoding='utf-8').read().replace('Snackworld',name)}
    once[name+'.plgInfo']=re.sub(r'Summary:.*?(?=\nCompatibility:)','Summary: '+J.get('about',name)+'\n\nDescription: |\n  '+J.get('about',name)+'\n',once[name+'.plgInfo'],flags=re.S)
    n=0
    for f,b in new.items():
        if rd(f)!=b:n+=1;os.makedirs(os.path.dirname(out+'/'+f) or '.',exist_ok=True);open(out+'/'+f,'wb').write(b);os.chmod(out+'/'+f,os.stat(src+'/'+f).st_mode if f in fs else 0o644)
    for f in set(old['files'])-set(new):
        if rd(f) is not None and H(rd(f))==old['files'][f]:os.remove(out+'/'+f)
    for f,t in once.items():                              # 初めの 1 回だけ置く。以後はゲームごとの物
        if rd(f) is None:os.makedirs(os.path.dirname(out+'/'+f) or '.',exist_ok=True);open(out+'/'+f,'w',encoding='utf-8').write(t);n+=1
    if mj:open(out+'/menu.json','w',encoding='utf-8').write(once['menu.json'])
    json.dump({'from':git(src,'rev-parse','--short','HEAD').strip(),'files':{f:H(b) for f,b in sorted(new.items()) if f in fs}},open(lock,'w'),indent=0)
    if not os.path.isdir(out+'/.git'):subprocess.run(['git','init','-q','-b','main',out],check=True)
    print('%s: 書いたファイル %d（共通 %d 個、元 %s）。次: bash A/tools/re/build.sh %s'%(out,n,len(fs),git(src,'rev-parse','--short','HEAD').strip(),out))
if __name__=='__main__':
    v=[x for x in sys.argv[1:] if x!='--force']
    if len(v)==3 and v[0]=='draft':draft(*v[1:])
    elif len(v) in(3,4) and v[0]=='make':make(v[1],os.path.abspath(v[2]),v[3] if len(v)>3 else None,'--force' in sys.argv)
    else:sys.exit(__doc__)
