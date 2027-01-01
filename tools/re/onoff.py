#!/usr/bin/env python3
"""ビルドした 3gx の項目を、本物のゲームのコードの上で ON → OFF し、どこを書き換えるか、OFF で全部戻るか、実機でだめだった場所でないかを調べる（全項目で約 3 秒）
  onoff.py [名前の一部…] [--3gx ファイル]    名前なし = 数と、問題のある物だけ。名前あり = 書き換える命令の前と後も出す
ゲームは動いていない（プレイヤーなどは無い）ので、分かるのは ON にした瞬間の書き換えだけ。「書き換えなし」は、遊んでいる時だけ働く項目"""
import collections,lzma,os,re,struct,sys,tempfile
HERE=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[HERE,HERE+'/../preview'];import an
import numpy as np
from unicorn import UcError
from unicorn.arm_const import *
from run3gx import Runner,PluginError,EXE,HEAP,TEXT
from preview import Menu,text_of
SIZE=an.SEG['end']-an.B+3&~3;GAME=an.code[:SIZE]+bytes(SIZE-len(an.code[:SIZE]));STOP=0x0FF00000
class Game(Runner):
    def fake_game(s):                                     # 画面を動かす小さな見せかけ（先頭の 0x4000）だけ残し、後ろは本物
        s.wr(TEXT,GAME);super().fake_game()
    def snap(s):return [(a,s.rd(a,n)) for a,n in((EXE,s.exe_size),(HEAP,s.heap_size))]
    def call(s,f,arg):
        u=s.uc;u.context_restore(s.blank);s.cur=s.main;s.stop=None;s.yielded=False
        for r,v in((UC_ARM_REG_CPSR,0x30 if f&1 else 0x10),(UC_ARM_REG_C13_C0_3,s.main.tls),(UC_ARM_REG_R0,arg),(UC_ARM_REG_SP,0x0FFE0000),(UC_ARM_REG_LR,STOP)):u.reg_write(r,v)
        try:u.emu_start(f,STOP,timeout=2000000)
        except UcError as x:return '落ちる: '+(s.stop or str(x))
        return None if u.reg_read(UC_ARM_REG_PC)==STOP else '途中で止まる: '+(s.stop or ('待ちに入った' if s.yielded else '2 秒で終わらない'))
def main():
    v=sys.argv[1:];p=an.D+'/build'
    if '--3gx' in v:i=v.index('--3gx');path=v[i+1];del v[i:i+2]
    else:path=next((p+'/'+x for x in sorted(os.listdir(p)) if x.endswith('.3gx')),None) if os.path.isdir(p) else None
    if not path:sys.exit('先に bash tools/re/build.sh <クローン>')
    tid=int(an.SEG['id'],16);sd=tempfile.mkdtemp(prefix='sd3gx');f=sd+'/luma/plugins/%016X'%tid;os.makedirs(f);open(f+'/plugin.3gx','wb').write(open(path,'rb').read())
    r=Game(path,lzma.open(HERE+'/../preview/font.bcfnt.xz').read(),sd,tid);m=Menu(r)
    for _ in range(20):
        r.frames(30)
        try:m.find();break
        except PluginError:pass
    E=[]
    def walk(n,q):
        for k in n.get('items',()):
            k['full']=q+re.sub(r'\x1b...|\x18','',text_of(m.string(k['at']+m.NAME)),flags=re.S);walk(k,k['full']+' > ')
            if k['type']=='check' and(not v or any(x in k['full'] for x in v)):E.append(k)
    walk(m.tree(),'');sn=r.snap();g0=np.frombuffer(GAME,'<u4');K=[];use=collections.defaultdict(list);N=collections.Counter();bad=collections.defaultdict(list);see=collections.defaultdict(list)
    skip=0x4000//4                                        # 見せかけの所は比べない
    for k in E:
        for a,b in sn:r.wr(a,b)
        r.wr(TEXT,GAME);at=k['at'];own=r.r32(at+132);fn=r.r32(at+m.GAME);err=None;fl=r.rd(at+m.EFLAGS,1)[0]&~3
        for st in(3,1,1):                                 # ON になった時と、その後の 2 回
            r.wr(at+m.EFLAGS,bytes([fl|st]));err=err or r.call(fn,own)
        on=np.frombuffer(r.rd(TEXT,SIZE),'<u4').copy();w=[int(i) for i in np.nonzero(on!=g0)[0] if i>=skip]
        if not err:
            r.wr(at+m.EFLAGS,bytes([fl|2]));err=r.call(fn,own)
        off=np.frombuffer(r.rd(TEXT,SIZE),'<u4');left=[i for i in w if off[i]!=g0[i]];ad=lambda i:an.B+4*i
        code=[i for i in left if g0[i]!=0];cave=[i for i in left if g0[i]==0];hook=set()
        for i in code:                                    # わざと残すフック（空き場所か 3gx へ飛ぶ命令）と、それに続いて書き換えた命令
            x=int(off[i])
            if x==0xe51ff004 and EXE<=int(off[i+1])<EXE+r.exe_size:hook|={i,i+1}      # ldr pc,[pc,#-4] と番地
            if x>>25&7==5:
                t_=ad(i)+8+((x&0xffffff^0x800000)-0x800000)*4;j=(t_-an.B)//4
                if EXE<=t_<EXE+r.exe_size or 0<=j<len(g0) and g0[j]==0 and off[j]!=0 or t_>=an.TEXT:
                    hook.add(i)
                    for d in(1,-1):
                        while i+d in code:i+=d;hook.add(i)
        code=[i for i in code if i not in hook]
        if hook:N['OFF でもフックを残す']+=1;K.append(k['full'])
        for i in w:
            if g0[i]:use[ad(i)].append((k['full'],int(on[i])))
        for i in w:                                       # 実機でだめだった場所
            if g0[i] and(c:=an.L.get(ad(i)) or an.L.get(an.own(ad(i)))) and(c[-1][1]=='通らない' or c[-1][1]=='効果なし' and ad(i) in an.L):(bad if c[-1][1]=='通らない' else see)['実機で「%s」だった場所を書き換える %x（%s）'%(c[-1][1],ad(i),c[-1][0])].append(k['full'])
        N['書き換えあり' if w else '書き換えなし']+=1
        if err and '待ちに入った' in err:N['画面や待ちがあり、調べられない']+=1
        elif err:bad[err].append(k['full'])
        if code:bad['OFF で戻らない '+' '.join('%x'%ad(i) for i in code[:8])].append(k['full'])
        if v:
            print('%s: 書き換え %d 語、空き場所に足した処理 %d 語（OFF の後に残る %d 語）'%(k['full'],sum(g0[i]!=0 for i in w),sum(g0[i]==0 for i in w),len(cave)))
            for i in [i for i in w if g0[i]][:12]:print('  %x in %x%s: %08x → %08x%s'%(ad(i),an.own(ad(i)),an.name(an.own(ad(i))),g0[i],on[i],an.tag(ad(i))))
    print('項目 %d: %s'%(len(E),' '.join('%s %d'%x for x in N.items())))
    for a,u in sorted(use.items()):
        if len({x for _,x in u})>1:g=[x for x,_ in u];bad['同じ番地に違う命令: '+' / '.join(g[:4])+(' … ほか %d'%(len(g)-4) if len(g)>4 else '')].append('%x'%a)
    print('\n'.join('× %s: %s'%(x,' / '.join(y[:6])+(' … ほか %d'%(len(y)-6) if len(y)>6 else '')) for x,y in bad.items()) or '問題なし')
    if see:print('\n'.join('？ %s: %s'%(x,' / '.join(dict.fromkeys(y))) for x,y in see.items()))
    if v and K:print('OFF でもフックを残す（3gx の側で何もしない事を、ソースで確かめる）: '+' / '.join(K))
if __name__=='__main__':main()
