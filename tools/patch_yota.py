#!/usr/bin/env python3
"""Customise YotaPlugin-Nocheat.3gx (only the exact build whose SHA-256 is below).

usage: patch_yota.py original.3gx custom.3gx [NAME]

- shows and uses NAME (4 ASCII letters, default Nova) instead of "Yota", also for the
  folder and files on the SD card; only the addresses/names needed for updates are kept
- no automatic checks/prompts when the menu is first opened
- removes: feedback to the author, news and replies, the start-up check settings,
  the modified Luma3DS install/update entries and release notes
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

# 2. skip creating the feedback, start-up check settings and news entries
put(0x0702d16c, 0xe3a00018, branch(0x0702d16c, 0x0702d1cc))
put(0x0702d4e4, 0xe3a00018, branch(0x0702d4e4, 0x0702d53c))
put(0x0702e7a0, 0xe3a00018, branch(0x0702e7a0, 0x0702e7f8))  # "show news"

#    recent release notes: no "plugin or modified Luma3DS?" question, always the plugin
put(0x07008c70, 0xe59f0610, 0xe3a05000)                       # mov r5, #0 (choice)
put(0x07008c78, 0xe5903000, branch(0x07008c78, 0x07008d1c))

# 3. update folder: {update, news, dict, luma, luma update} -> {update, dict}
put(0x0702d3ac, 0xe58d90a0, 0xe58d909c)  # str r9, [sp, #0x9c]
put(0x0702d3b0, 0xe58d309c, 0xe58d30a0)  # str r3, [sp, #0xa0]  (past the new end)
put(0x0702d414, 0xe28ba014, 0xe28ba008)  # end = begin + 2 entries

# 4. texts
retarget(find('アップデート・お知らせ'), find('アップデート', tail=True), *OTHER)
free = find('要望・質問・エラー報告などを製作者に送ります。エラー報告では、ログと ON のコードの一覧も送ります。')
size = len(cstr(free).encode()) + 1
assert len(refs(free, free + size)) == 1     # only used by the removed entry
warn = '\n※公式版に置き換わり、\nカスタムした内容は消えます。\nアップデートしますか？'.encode() + b'\0'
assert len(warn) <= size
d[off(free):off(free) + size] = warn.ljust(size, b'\0')
retarget(find('\nアップデートしますか？'), free, *UPDATE)
def shorten(old, new):
    a, o, n = find(old), old.encode(), new.encode()
    assert len(n) <= len(o) and not refs(a + 1, a + len(o) + 1)
    d[off(a):off(a) + len(o)] = n.ljust(len(o), b'\0')
shorten('このプラグインか拡張版 Luma3DS の、最近 10 個のアップデート内容を表示します。\nインターネットにつながっている必要があります。',
        'このプラグインの、最近 10 個のアップデート内容を表示します。\nインターネットにつながっている必要があります。')

# 5. rename. Same length, so no string or file offset moves.
NAME = sys.argv[3] if len(sys.argv) > 3 else 'Nova'
assert len(NAME) == 4 and NAME.isascii() and NAME.isalpha()
line = 'Discord: yota1430'.encode()          # about text; its tail is shared, so keep the length
assert d.count(line) == 1
i = d.index(line)
d[i:i + len(line)] = 'カスタム版'.encode().ljust(len(line))
for text in ('新しいバージョンがありますが、%sがありません。', '新しいバージョンがありますが、%sがありません',
             'アップデート確認: %%s があるが %sが添付されていない'):
    shorten(text.replace('%s', 'YotaPlugin-Nocheat.3gx ', 1) if '%%' not in text else text % 'YotaPlugin-Nocheat.3gx ',
            text.replace('%s', '配布ファイル', 1) if '%%' not in text else text % '配布ファイル')
asset = off(find('YotaPlugin-Nocheat.3gx', tail=True))   # file name looked up in the GitHub release
at = d.find(b'Yota')
while at >= 0:
    keep = at == asset or d[at:at + 8] == b'Yota1430' or d[at - 9:at] == b'Yota1430/' or d[at - 2:at] == b'X-'   # URLs, HTTP headers
    if not keep: d[at:at + 4] = NAME.encode()
    at = d.find(b'Yota', at + 4)

for net in ('https://api.github.com/repos/Yota1430/Yota-Plugin.3gx/releases/', 'Yota1430/Yota-Plugin.3gx',
            'YotaPlugin-Nocheat.3gx'):
    find(net, tail=True)                                 # raises if an update address was changed

open(sys.argv[2], 'wb').write(d)
print(sys.argv[2], len(d), 'bytes', hashlib.sha256(d).hexdigest())
