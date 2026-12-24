#!/usr/bin/env python3
"""Customise YotaPlugin-Nocheat.3gx v2.7.0 (only the exact build whose SHA-256 is below).

usage: patch_yota.py original.3gx custom.3gx [NAME] [OWNER/REPO] [MINOR]

- shows and uses NAME (4 ASCII letters, default Mana) instead of "Yota", also for the
  folder and files on the SD card; updates and the dictionary come from
  the dist/ folder on the default branch of OWNER/REPO (public), written by publish.py;
  raise MINOR for every new version so that consoles see it as newer
- no automatic checks/prompts when the menu is first opened, and no prompt to switch to
  the author's game-specific build
- removes: feedback to the author, news and replies, the start-up check settings,
  the modified Luma3DS install/update entries and release notes
- keeps the manual update check and dictionary download
- analysis tools, useful tools and string encoding move from "other tools" to the main menu
- flick input for the plugin's keyboard (tools/flick, built by tools/flick/build.sh)
"""
import gzip, hashlib, os, struct, sys, zlib

SHA = 'da8a62dcd1ed7b0109fd7ab1260c6995ad68d0aab72aad42155fe4d427f331ca'
BASE, CODE = 0x07000100, 0x220
d = bytearray(open(sys.argv[1], 'rb').read())
if hashlib.sha256(d).hexdigest() != SHA:
    raise SystemExit('unsupported build: patch addresses would be wrong')
ROMFS = struct.unpack_from('<I', d, len(d) - 16)[0]   # appended RomFS: offset, 0, size, 'YRFS'
END = BASE + ROMFS - CODE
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

OTHER = (0x070657c8, 0x070677a0)   # OtherTools_Menu

# 1. StartupCheck_IsEnabled(i) always returns 0: nothing runs automatically, and the
#    menu shows every manual entry (they are hidden while their start-up check is on).
put(0x070777dc, 0xe92d4010, 0xe3a00000)  # mov r0, #0
put(0x070777e0, 0xe1a04000, 0xe12fff1e)  # bx lr
#    no "download the build for this game?" prompt; always this one file name
put(0x0700bc64, 0xe92d4030, 0xe12fff1e)  # bx lr
put(0x070019cc, 0xe92d4010, 0xe59f009c)  # ldr r0, [0x07001a70]  (general build's file name)
put(0x070019d0, word(0x070019d0), 0xe12fff1e)  # bx lr

# 2. skip creating the feedback, start-up check settings and news entries
put(0x07065818, 0xe3a00018, branch(0x07065818, 0x07065878))
put(0x07065b90, 0xe3a00018, branch(0x07065b90, 0x07065be8))
put(0x07066f08, 0xe3a00018, branch(0x07066f08, 0x07066f60))  # "show news"

#    recent release notes: no "plugin or modified Luma3DS?" question, always the plugin
put(0x070062f8, 0xe59f0550, 0xe3a05000)                       # mov r5, #0 (choice)
put(0x07006300, 0xe5903000, branch(0x07006300, 0x070063a4))

# 3. update folder: {update, news, dict, luma, luma update} -> {update, dict}
put(0x07065a58, 0xe58d90a0, 0xe58d909c)  # str r9, [sp, #0x9c]
put(0x07065a5c, 0xe58d309c, 0xe58d30a0)  # str r3, [sp, #0xa0]  (past the new end)
put(0x07065ac0, 0xe28ba014, 0xe28ba008)  # end = begin + 2 entries

# 4. texts
retarget(find('アップデート・お知らせ'), find('アップデート', tail=True), *OTHER)
def shorten(old, new):
    a, o, n = find(old), old.encode(), new.encode()
    assert len(n) <= len(o) and not refs(a + 1, a + len(o) + 1)
    d[off(a):off(a) + len(o)] = n.ljust(len(o), b'\0')
shorten('このプラグインか拡張版 Luma3DS の、最近 10 個のアップデート内容を表示します。\nインターネットにつながっている必要があります。',
        'このプラグインの、最近 10 個のアップデート内容を表示します。\nインターネットにつながっている必要があります。')

# 5. rename. Same length, so no string or file offset moves.
NAME = sys.argv[3] if len(sys.argv) > 3 else 'Mana'
assert len(NAME) == 4 and NAME.isascii() and NAME.isalpha()
line = 'Discord: yota1430'.encode()          # about text; its tail is shared, so keep the length
assert d.count(line) == 1
i = d.index(line)
d[i:i + len(line)] = 'カスタム版'.encode().ljust(len(line))
for text in ('新しいバージョンがありますが、%sがありません。', '新しいバージョンがありますが、%sがありません',
             'アップデート確認: %%s があるが %sが添付されていない',
             'アップデート確認: 最新 (%%s の %sは今のファイルと同じ)'):
    shorten(text.replace('%s', 'YotaPlugin-Nocheat.3gx ', 1) if '%%' not in text else text % 'YotaPlugin-Nocheat.3gx ',
            text.replace('%s', '配布ファイル', 1) if '%%' not in text else text % '配布ファイル')
# 6. updates: static files in our own repository instead of the author's releases.
#    dist/latest and dist/releases have the same JSON format as the GitHub releases API.
REPO = sys.argv[4] if len(sys.argv) > 4 else 'mnaoki20081106-afk/3ds-analyzer'
free = find('要望・質問・エラー報告などを製作者に送ります。エラー報告では、ログと ON のコードの一覧も送ります。')
size = len(cstr(free).encode()) + 1
assert len(refs(free, free + size)) == 1     # only used by the removed feedback entry
RAW = 'https://raw.githubusercontent.com/'
new = [f'{RAW}{REPO}/HEAD/dist/', f'{REPO}/HEAD/dist']
blob = b''.join(t.encode() + b'\0' for t in new)
assert len(blob) <= size, 'repository name too long'
d[off(free):off(free) + size] = blob.ljust(size, b'\0')
freed = find('https://api.github.com/repos/Yota1430/Yota-Plugin.3gx/releases/')
olds = ['https://api.github.com/repos/Yota1430/Yota-Plugin.3gx/releases/', 'Yota1430/Yota-Plugin.3gx']
for old, addr, count in zip(olds, (free, free + len(new[0]) + 1), (1, 2)):
    a = find(old)
    r = refs(a, a + len(old) + 1)
    assert len(r) == count and all(word(x) == a for x in r), (old, r)
    for x in r: put(x, a, addr)
    d[off(a):off(a) + len(old)] = bytes(len(old))
raw, old_len = freed, len(olds[0])                    # release list: base address, in the freed space
assert len(RAW) <= old_len
d[off(raw):off(raw) + len(RAW)] = RAW.encode()
api = find('https://api.github.com/repos/')
assert refs(api, api + 30) == [0x07005d58]
put(0x07005d58, api, raw)
asset = find('YotaPlugin-Nocheat.3gx', tail=True)        # file name looked up in the release
assert len(refs(asset, asset + 23)) == 4
d[off(asset):off(asset) + 22] = f'{NAME}.3gx'.encode().ljust(22, b'\0')
# unreachable modified-Luma3DS downloads: invalid account name (string tails are shared, keep them)
shorten('3DS-WikiSearch/1.0 (https://github.com/Yota1430/Yota-Plugin.3gx)', '3DS-WikiSearch/1.0')
assert d.count(b'Yota1430') == 2
d[:] = d.replace(b'Yota1430', b'--------')
d[:] = d.replace(b'Yota', NAME.encode())

# 7. built-in guide: gzip file inside the RomFS, repacked
entries = []
_, _, _, _, _, _, _, fmo, fms, fdo = struct.unpack_from('<10I', d, ROMFS)
p = 0
while p < fms:                                           # file metadata table
    data, length = struct.unpack_from('<2Q', d, ROMFS + fmo + p + 8)
    nlen = struct.unpack_from('<I', d, ROMFS + fmo + p + 28)[0]
    name = d[ROMFS + fmo + p + 32:ROMFS + fmo + p + 32 + nlen].decode('utf-16le')
    entries.append((name, ROMFS + fmo + p + 16, ROMFS + fdo + data, length))
    p += 32 + (nlen + 3 & ~3)
name, size_at, start, length = next(e for e in entries if e[0].endswith('ガイド.txt'))
room = min([e[2] for e in entries if e[2] > start] + [len(d) - 16]) - start
text = gzip.decompress(bytes(d[start:start + length])).replace(b'Yota', NAME.encode())
MOVED = ('解析ツール', '便利ツール', '文字列のエンコード/デコード')
for t in MOVED: text = text.replace(f'その他のツール > {t}'.encode(), t.encode())
line, mark = '━' * 20, f"{'━' * 20}\n■ 電卓(Calculator)\n".encode()
nl = b'\r\n' if b'\r\n' in text else b'\n'
mark = mark.replace(b'\n', nl)
assert text.count(mark) == 1
text = text.replace(mark, f"""{line}
■ フリック入力(キーボード)
{line}

・かな・カナ・数字: キーを押したまま上下左右に動かして離すと入ります。
・「゛゜小」: 押すたびに変わります(か→が、つ→っ→づ)。
  左が ゛、右が ゜、上が 小 です。
・空白を左右に動かすと、カーソルが動きます。
・英字: 上下に動かすと、数字や記号が入ります。
・ボタン: A を押したまま十字キーで向きを選び、A を離すと入ります。
・続けてタップしたときの動きは
  「その他のツール > プラグインの設定 > フリック入力」で選べます。

""".encode().replace(b'\n', nl) + mark)
mark2 = '【コードエディタの Options】\n'.encode().replace(b'\n', nl)
assert text.count(mark2) == 1
text = text.replace(mark2, '''【GitHubからARコードを取り込む】
・メインメニューの「GitHubからARコードを取り込む」で、
  GitHub の cheats/<タイトル ID>.txt をダウンロードして、今のコードと入れ替えます。
・今のコードは先にバックアップします。
  「便利ツール > バックアップ > Action Replay の自動バックアップ」の「リストア」で戻せます。

【ウォッチポイント管理・ブレークポイント管理】
・一覧でアドレスを選ぶと、設定が 1 画面で開きます。緑は ON、赤は OFF です。
・ウォッチポイントは、OFF にしてもアドレスとヒットしたアドレスが残ります。
  もう一度 ON にするか設定を変えると、ヒットは 0 に戻ります。
・String で監視できるのは、先頭の 4 バイトまでです。
・Y か L / R で、ほかのアドレスに切り替わります。

'''.encode().replace(b'\n', nl) + mark2)
packed = None
for mem in (9, 8):
    for strategy in (0, 1):
        c = zlib.compressobj(9, zlib.DEFLATED, 31, mem, strategy)
        t = c.compress(text) + c.flush()
        if packed is None or len(t) < len(packed): packed = t
d[start:start + length] = bytes(length)
if len(packed) > room:                                   # does not fit any more: to the end of the RomFS
    end = len(d) - 16
    start = ROMFS + (end - ROMFS + 15 & ~15)
    d[end:end] = bytes(start - end + len(packed))
    struct.pack_into('<Q', d, size_at - 8, start - ROMFS - fdo)
    struct.pack_into('<I', d, len(d) - 8, len(d) - 16 - ROMFS)
d[start:start + len(packed)] = packed
struct.pack_into('<Q', d, size_at, len(packed))

# 8. version 2.MINOR.0
MINOR = int(sys.argv[5]) if len(sys.argv) > 5 else 7
assert 7 <= MINOR <= 255
for a in (0x07001e50, 0x070063d8, 0x07025f14, 0x07084224): put(a, 0xe3a03007, 0xe3a03000 | MINOR)
assert [word(0x071729f0 + i) for i in (0, 4, 8)] == [2, 7, 0]
put(0x071729f4, 7, MINOR)

#    the same menu paths in messages
for t in MOVED:
    old = f'その他のツール > {t}'.encode()
    while old in d[:ROMFS]:
        i = d.index(old)
        a, b = d.rindex(0, 0, i) + 1, d.index(0, i)
        s = d[a:b].decode()
        shorten(s, s.replace(old.decode(), t))

# 9. our own code (tools/flick): appended after .bss, whose zeros become part of the data segment
here = os.path.dirname(os.path.abspath(__file__))
blob = open(os.path.join(here, 'flick', 'flick.bin'), 'rb').read()
sym = {n: int(a, 16) for a, n in (l.split() for l in open(os.path.join(here, 'flick', 'flick.sym')))}
ro_size, data_off, data_size, bss = (struct.unpack_from('<I', d, o)[0] for o in (0x68, 0x60, 0x6c, 0x70))
assert data_off + data_size == ROMFS and END + bss == 0x071bc920 and len(blob) % 4 == 0
i = sym['hook_repo'] - 0x071bc920
assert blob[i:i + 11] == b'OWNER/REPO\0' and len(REPO) < 64
blob = blob[:i] + REPO.encode().ljust(64, b'\0') + blob[i + 64:]
def call(src, name): return branch(src, sym[name]) | 0x01000000
def jump(src, name): return branch(src, sym[name])
put(0x07001df8, branch(0x07001df8, 0x070e1aac), jump(0x07001df8, 'hook_menu'))     # three folders moved out of "other tools"
put(0x07065d24, branch(0x07065d24, 0x070e1d38) | 0x01000000, call(0x07065d24, 'hook_settings'))
put(0x07094b34, word(0x07094b34), jump(0x07094b34, 'hook_build_kana'))
put(0x07094c5c, word(0x07094c5c), jump(0x07094c5c, 'hook_build_letters'))
put(0x07096184, branch(0x07096184, 0x070ae164) | 0x01000000, call(0x07096184, 'hook_event'))
put(0x07096e7c, branch(0x07096e7c, 0x0708f56c) | 0x01000000, call(0x07096e7c, 'hook_next_face'))
put(0x07092b88, 0xe5d431b0, jump(0x07092b88, 'hook_draw_stub'))
put(0x07092b14, 0xe5d40038, branch(0x07092b14, 0x07092b88))   # no mark under the old position of the face's key
#    7 key faces instead of 6: array moved, and the loops over it
faces = refs(0x071b4698, 0x071b46e0)
assert len(faces) == 13 and not [a for a in refs(0x071b4698, 0x071b46e0) if not 0x0708f000 < a < 0x07099000]
for a in faces: put(a, word(a), word(a) - 0x071b4698 + sym['flick_faces'])
for a, reg in ((0x07095bbc, 7), (0x07095cdc, 8)): put(a, 0xe3a00007 | reg << 12, 0xe3a00008 | reg << 12)
put(0x07095e10, 0x03a07007, 0x03a07008)
#    keyboard without colours: black, white and grey (only its drawing function uses these)
for a, old, grey in ((0x071a82cc, 0x3c78d2ff, 0x606060ff),    # selected
                     (0x071a82d0, 0x50608cff, 0x606060ff),    # lines
                     (0x071a82d4, 0x1e263cff, 0x000000ff),    # candidates and popup
                     (0x071a82d8, 0x828296ff, 0x808080ff),    # text box border
                     (0x071a82dc, 0x383842ff, 0x000000ff),    # text box
                     (0x07196868, 0x188090ff, 0x606060ff),    # button in the text box, pressed
                     (0x0719686c, 0x26b0c4ff, 0x303030ff)): put(a, old, grey)
KB = (0x07095798, 0x07098800)
def retext(old, name): retarget(find(old), sym[name], *KB)
retext('SELECT : かな → カナ → 英数 → 記号\n', 'help_select')
retext('かなのキーで \ue000 長押し : ゛ ゜ 小 の小窓\n', 'help_hold')
retext('　(\ue006 左右で選んで、\ue000 を離すと入る)', 'help_hold2')
retext('かなを長押し : ゛ ゜ 小 を選択可能\n', 'help_touch')
#    delete key right after a conversion: removes one character instead of going back to the kana
put(0x0709514c, branch(0x0709514c, 0x07095268) & 0x0fffffff, branch(0x0709514c, 0x07095268))
shorten('確定した直後に削除キー : かなに戻る\n', '')
#    one-screen settings of watchpoints and breakpoints (tools/flick/watch.c); the lists stay
for a, old, name in ((0x070626c4, 0x070e2e80, 'hook_wp_list'), (0x07062cfc, 0x070e2e80, 'hook_wp_detail'),
                     (0x07019540, 0x070e2e80, 'hook_bp_list'), (0x07019980, 0x070e2e80, 'hook_bp_detail'),
                     (0x07062544, 0x070ae96c, 'hook_wp_info'), (0x0706286c, 0x070ae96c, 'hook_wp_info'),
                     (0x07062878, 0x07003084, 'hook_wp_color')):
    put(a, branch(a, old) | 0x01000000, call(a, name))
put(0x070aed5c, word(0x070aed5c), jump(0x070aed5c, 'hook_free_slot'))
#    breakpoints replace one instruction, which may be a branch or PC-relative (tools/flick/bp.c)
for a, name in ((0x0701755c, 'hook_bp_on'), (0x070176bc, 'hook_bp_off'),
                (0x07017e0c, 'hook_bp_original'), (0x07017e94, 'hook_bp_remove')):
    put(a, word(a), jump(a, name))
put(0x07018ebc, branch(0x07018ebc, 0x0701733c) | 0x01000000, call(0x07018ebc, 'hook_bp_ok'))
put(0x07018ed4, branch(0x07018ed4, 0x0701733c) | 0x01000000, 0xe3a00001)   # second instruction: always fine
put(0x07018e88, 0xe287e008, 0xe287e004)   # two breakpoints may be next to each other
put(0x07018f70, 0xe2828008, 0xe2828004)
shorten('この位置には設定できません。\n\n%08X: %08X\n%08X: %08X\n\n分岐命令 / PC 相対命令が含まれています。\n1、2 命令ずらしてください。',
        'この位置には設定できません。\n\n%08X: %08X\n%08X: %08X\n\n動かせない命令です。\n1、2 命令ずらしてください。')
i = ROMFS
d[i:i] = bytes(bss) + blob
struct.pack_into('<2I', d, 0x6c, data_size + bss + len(blob), 0)
struct.pack_into('<I', d, len(d) - 16, ROMFS + bss + len(blob))

# 10. header checksum: Luma3DS adds up all words of code + rodata + data and refuses to load
#    the plugin ("This plugin file is corrupted.") if the sum differs. Must stay the last step.
def checksum():
    offs, sizes = struct.unpack_from('<3I', d, 0x58), struct.unpack_from('<3I', d, 0x64)
    image = b''.join(d[o:o + n] for o, n in zip(offs, sizes))
    return sum(struct.unpack(f'<{len(image) // 4}I', image)) & 0xffffffff
struct.pack_into('<I', d, 0x34, checksum())

open(sys.argv[2], 'wb').write(d)
print(sys.argv[2], len(d), 'bytes', hashlib.sha256(d).hexdigest())
