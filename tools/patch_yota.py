#!/usr/bin/env python3
"""Customise YotaPlugin-Nocheat.3gx (only the exact build whose SHA-256 is below).

usage: patch_yota.py original.3gx custom.3gx

- no automatic checks/prompts when the menu is first opened
- removes: feedback to the author, "news and replies", the start-up check settings
- keeps manual update checks, with a warning that an official update replaces this build
"""
import hashlib, struct, sys

SHA = '1f8f20b468198f2129b5666a37d8d0f7de2b150af2f39151c7402e2dd0625d73'
BASE, CODE = 0x07000100, 0x220
d = bytearray(open(sys.argv[1], 'rb').read())
if hashlib.sha256(d).hexdigest() != SHA:
    raise SystemExit('unsupported build: patch addresses would be wrong')
END = BASE + 0x1b0cb4 - CODE
off = lambda a: a - BASE + CODE
word = lambda a: struct.unpack_from('<I', d, off(a))[0]

def put(addr, old, new):
    assert word(addr) == old, f'{addr:#x}: {word(addr):#x} != {old:#x}'
    struct.pack_into('<I', d, off(addr), new)

def branch(src, dst): return 0xea000000 | ((dst - src - 8) >> 2 & 0xffffff)

def cstr(addr): return bytes(d[off(addr):d.index(0, off(addr))]).decode()

def find(text, tail=False):
    """address of a NUL-terminated string (tail: may be the end of a longer one)"""
    if tail: return d.index(text.encode() + b'\0') - CODE + BASE
    return d.index(b'\0' + text.encode() + b'\0') + 1 - CODE + BASE

def refs(lo, hi): return [a for a in range(BASE, END - 3, 4) if lo <= word(a) < hi]

def retarget(old_str, new_addr, lo, hi):
    """repoint the only literal-pool reference to old_str inside a function"""
    r = [a for a in refs(old_str, old_str + 1) if lo <= a < hi]
    assert len(r) == 1, r
    put(r[0], old_str, new_addr)

OTHER = (0x0702d11c, 0x0702f200)   # OtherTools_Menu
UPDATE = (0x07007fa0, 0x07008c6c)  # Update_Check

# 1. StartupCheck_IsEnabled(i) always returns 0: nothing runs automatically, and the
#    menu shows every manual entry (they are hidden while their start-up check is on).
put(0x0703746c, 0xe92d4010, 0xe3a00000)  # mov r0, #0
put(0x07037470, 0xe1a04000, 0xe12fff1e)  # bx lr

# 2. skip creating the feedback entry and the start-up check settings entry
put(0x0702d16c, 0xe3a00018, branch(0x0702d16c, 0x0702d1cc))
put(0x0702d4e4, 0xe3a00018, branch(0x0702d4e4, 0x0702d53c))

# 3. update folder: {update, news, dict, luma, luma update} -> without news
put(0x0702d3ac, 0xe58d90a0, 0xe58d909c)  # str r9, [sp, #0x9c]
put(0x0702d3b0, 0xe58d309c, 0xe58d30a8)  # str r3, [sp, #0xa8]  (past the new end)
put(0x0702d3b8, 0xe58d80a4, 0xe58d80a0)  # str r8, [sp, #0xa0]
put(0x0702d3bc, 0xe58d30a8, 0xe58d30a4)  # str r3, [sp, #0xa4]
put(0x0702d414, 0xe28ba014, 0xe28ba010)  # end = begin + 4 entries

# 4. texts
retarget(find('アップデート・お知らせ'), find('アップデート', tail=True), *OTHER)
free = find('要望・質問・エラー報告などを製作者に送ります。エラー報告では、ログと ON のコードの一覧も送ります。')
size = len(cstr(free).encode()) + 1
assert len(refs(free, free + size)) == 1     # only used by the removed entry
warn = '\n※公式版に置き換わり、\nカスタムした内容は消えます。\nアップデートしますか？'.encode() + b'\0'
assert len(warn) <= size
d[off(free):off(free) + size] = warn.ljust(size, b'\0')
retarget(find('\nアップデートしますか？'), free, *UPDATE)
news = find('製作者からのお知らせを表示します。\n新しいお知らせは、メニューを初めて開いたときにも表示されます。')
cut = news + len('製作者からのお知らせを表示します。'.encode())
assert not refs(cut, news + len(cstr(news).encode()) + 1)
d[off(cut)] = 0

open(sys.argv[2], 'wb').write(d)
print(sys.argv[2], len(d), 'bytes', hashlib.sha256(d).hexdigest())
