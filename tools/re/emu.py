"""ゲームのコードを Unicorn で動かす。VFP は有効。毎命令フックは使わない（遅い）。
  from emu import *
  e=Emu(patch={0x42c580:(0xe1d400b0, bl(0x42c580,0x792700))}, plugin=True)   # (元の命令, 新しい命令)
    # plugin=True でビルドした 3gx も載せる
  e.stub(0x4eb360, lambda e: 1)          # その番地だけ止めて置き換える。返り値が r0
  e.native(memcpy=0x..., memset=0x...)   # 重い標準関数を Python で済ませる
  print(hex(e.call(0x5d4804, r0, r1, r2)))
"""
import glob,json,os,struct,sys
D=os.path.realpath(os.path.join(os.environ.get('RE_HOME',os.path.expanduser('~/re')),os.environ.get('GAME','current')));sys.path.insert(0,os.path.dirname(D)+'/lib')
SEG=json.load(open(D+'/seg.json'))
from unicorn import *;from unicorn.arm_const import *
BASE,END=SEG['text'][0],SEG['end']+0xfff&~0xfff      # .bss まで
STOP,STACK,HEAP=0x0ffff000,0x0e000000,0x0c000000
bl=lambda a,b:0xEB000000|((b-a-8)>>2&0xffffff)
GAME=open(D+'/dec.bin','rb').read()
def elf():
    q=glob.glob(D+'/build/*.elf')
    if not q:sys.exit('先に bash tools/re/build.sh <プラグインのクローン>')
    x=open(q[0],'rb').read();sh,=struct.unpack_from('<I',x,32);ph,=struct.unpack_from('<I',x,28);pn,=struct.unpack_from('<H',x,44);sn,=struct.unpack_from('<H',x,48)
    seg=[struct.unpack_from('<8I',x,ph+32*i) for i in range(pn)];sec=[struct.unpack_from('<10I',x,sh+40*i) for i in range(sn)];sym={}
    for s in sec:
        if s[1]==2:
            st=sec[s[6]][4]
            for o in range(s[4],s[4]+s[5],16):
                n,v=struct.unpack_from('<2I',x,o);n=x[st+n:x.index(b'\0',st+n)].decode()
                if n and n[0]!='$':sym[n]=v
    return x,[s for s in seg if s[0]==1],sym
class Emu:
    def __init__(s,patch={},plugin=False):
        u=s.u=Uc(UC_ARCH_ARM,UC_MODE_ARM);s.sym={};s.last=None
        u.mem_map(BASE,END-BASE);u.mem_write(BASE,GAME);u.mem_map(HEAP,0x1000000);u.mem_map(STACK,0x100000);u.mem_map(STOP,0x1000)
        u.reg_write(UC_ARM_REG_C1_C0_2,0xf<<20);u.reg_write(UC_ARM_REG_FPEXC,1<<30)          # VFP（CP10/CP11）
        if plugin:
            x,seg,s.sym=elf();lo=min(p[2] for p in seg)&~0xfff;hi=max(p[2]+p[5] for p in seg)+0xfff&~0xfff;u.mem_map(lo,hi-lo)
            for p in seg:u.mem_write(p[2],x[p[1]:p[1]+p[4]])
        for a,v in patch.items():                            # 番地: 新しい命令 か 番地: (元の命令, 新しい命令)
            if isinstance(v,tuple):
                assert s.r(a)==v[0],'%x の元の命令は %08x（版が違うか、番地が違う）'%(a,s.r(a));v=v[1]
            s.w(a,v)
        s.top=HEAP;u.reg_write(UC_ARM_REG_SP,STACK+0xff000)
    def w(s,a,*v):s.u.mem_write(a,struct.pack('<%dI'%len(v),*(x&0xffffffff for x in v)))
    def r(s,a):return struct.unpack('<I',s.u.mem_read(a,4))[0]
    def f(s,a):return struct.unpack('<f',s.u.mem_read(a,4))[0]
    def reg(s,n,v=None):
        i=UC_ARM_REG_R0+n if n<13 else (UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC)[n-13]
        return s.u.reg_read(i) if v is None else s.u.reg_write(i,v&0xffffffff)
    def alloc(s,n):
        a=s.top;s.top+=n+15&~15;return a
    def stub(s,a,fn):
        def h(u,a_,z,_):
            v=fn(s);lr=s.reg(14)
            if v is not None:s.reg(0,v)
            t=lr&1;c=u.reg_read(UC_ARM_REG_CPSR);u.reg_write(UC_ARM_REG_CPSR,c&~0x20|t<<5);u.reg_write(UC_ARM_REG_PC,lr)
        s.u.hook_add(UC_HOOK_CODE,h,None,a,a);s.u.ctl_flush_tb()   # begin=end。範囲なしは禁止
    def native(s,memcpy=None,memset=None):
        if memcpy:s.stub(memcpy,lambda e:e.reg(2) and e.u.mem_write(e.reg(0),bytes(e.u.mem_read(e.reg(1),e.reg(2)))))
        if memset:s.stub(memset,lambda e:e.u.mem_write(e.reg(0),bytes([e.reg(1)&255])*e.reg(2)))
    def go(s,a,end,timeout=5):
        try:s.u.emu_start(a,end,timeout=int(timeout*1e6))
        except UcError as x:s.die(str(x))
        if s.reg(15)!=end:s.die('%g 秒で終わらない'%timeout)
        return s.reg(0)
    def call(s,a,*args,timeout=5):
        for i,v in enumerate(args[:4]):s.reg(i,v)
        for i,v in enumerate(args[4:]):s.w(s.reg(13)+4*i,v)
        s.reg(14,STOP);return s.go(s.sym.get(a,a),STOP,timeout)
    def die(s,why):                                     # 逆アセンブルするのは止まった時だけ
        from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM,CS_MODE_THUMB
        pc=s.reg(15);t=s.u.reg_read(UC_ARM_REG_CPSR)>>5&1;o=['%s  pc=%x lr=%x'%(why,pc,s.reg(14)),' '.join('r%d=%x'%(i,s.reg(i)) for i in range(13))]
        try:o+=['%s %x: %s %s'%('>>' if i.address==pc else '  ',i.address,i.mnemonic,i.op_str) for i in Cs(CS_ARCH_ARM,CS_MODE_THUMB if t else CS_MODE_ARM).disasm(bytes(s.u.mem_read(pc-16,32)),pc-16)]
        except UcError:o.append('（pc の場所にコードが無い）')
        raise RuntimeError('\n'.join(o)) from None
