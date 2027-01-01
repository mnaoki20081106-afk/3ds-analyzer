#!/usr/bin/env python3
"""メニューの一覧（preview.py --list の出力）を、説明文の決まりと比べる。
  lint.py 後.txt [前.txt]     前.txt があれば、前から変わった項目だけを見る
× = 必ず直す（終了コード 1）  ？ = 目で見て決める。判断の決まりは .claude/skills/re/references/menu-notes.md"""
import re,sys
NG=[(r'常に|いつも|毎フレーム|書き換え|書き戻|書き続け','書き換えるのは当たり前なので書かない'),(r'OFF ?(で|に(する|すれば)).{0,6}(元に|戻)|歯車から|戦闘中に使ってください','書かなくても分かる'),
    (r'先にセーブ|前にセーブ','セーブを触るコードに見える。セーブに残る物だけ「元に戻せない」と書く'),
    (r'十字キー|十字ボタン|スティック|スライドパッド|Cスティック|(?<![A-Za-z])(ZL|ZR|[ABXYLR](?=ボタン|を押|\+|＋))','キーは文字ではなく 3DS フォントの記号（Unicode.h の FONT_…）で書く')]
NUM=re.compile(r'\d+(\.\d+)?\s*〜\s*\d')
def parse(t):                                             # [項目の道, 種類, 説明文, {ホットキーの名前: キー}]
    o=[]
    for l in t.splitlines():
        m=re.fullmatch(r'(\S.*?)  \[([a-z+]+)\]',l)
        if m:o.append([m[1],m[2],[],{},0])
        elif o:
            e=o[-1];l=l.strip()
            if l=='Hotkeys:':e[4]=1
            elif e[4] and ':' in l:k,v=l.rsplit(':',1);e[3][k]=v.strip()
            elif l:e[2].append(l)
    return [(p,k,'\n'.join(n),h) for p,k,n,h,_ in o]
def check(now,old=()):
    was={repr(x) for x in old};bad=[];ask=[]
    for x in now:
        p,k,n,h=x
        if repr(x) in was:continue
        if k=='folder' and n:bad.append((p,'フォルダに説明文は書かない',n))
        for r,why in NG:
            for s in [n]+list(h):
                if m:=re.search(r,s):bad.append((p,why,m[0]))
        for a,v in h.items():
            if not v or '?' in v or '�' in v:bad.append((p,'ホットキーの記号が空か「?」',a))
        if 'gear' in k and re.search(r'[(（][^()（）]*\d[^()（）]*[)）]$',p) and not NUM.search(n):ask.append((p,'数字を入力するなら範囲と刻みを書く（選ぶだけなら要らない）',''))
        if NUM.search(n) and not re.search('整数|刻み|小数',n):bad.append((p,'整数だけか、刻みも書く',n))
    it=[x for x in now if x[1]!='folder'];w=[x for x in it if x[2] and not NUM.search(x[2]) and 'ネタ' not in x[0]]
    return bad,ask,len(w),len(it)
def report(now,old=()):
    bad,ask,w,n=check(now,old)
    for c,L in(('×',bad),('？',ask)):
        for p,why,s in L[:30]:print('%s %s: %s%s'%(c,p,why,'　← '+s.replace('\n',' / ')[:40] if s else ''))
        if len(L)>30:print('%s … ほか %d'%(c,len(L)-30))
    over=w*5>n
    print('説明文あり %d / %d 項目（数字入力とネタを除く。%d%%）%s　× %d　？ %d'%(w,n,100*w//max(n,1),'。2 割を超えた = 書きすぎ' if over else '',len(bad),len(ask)))
    return bool(bad or over and (not old or check(old)[2]<w))  # 前から多いだけなら止めない
if __name__=='__main__':
    if not 2<=len(sys.argv)<=3:sys.exit(__doc__)
    sys.exit(report(*(parse(open(f,encoding='utf-8').read()) for f in sys.argv[1:])))
