#!/usr/bin/env python3
"""Put a new version into dist/, from which the plugin updates itself after a push.

usage: publish.py original-2.7.0.3gx MINOR "notes (shown on the console)" [JPDict.bin]

Writes dist/vX/Mana.3gx, dist/latest and dist/releases (newest 10), in the JSON format
of the GitHub releases API that the plugin reads. Commit and push everything together.
"""
import datetime, hashlib, json, os, re, shutil, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
dist = os.path.join(here, '..', 'dist')
origin = subprocess.run(['git', '-C', here, 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip()
repo = os.environ.get('REPO') or '/'.join(re.split('[/:]', re.sub(r'(\.git)?/?$', '', origin))[-2:])
if not re.fullmatch(r'[\w.-]+/[\w.-]+', repo): raise SystemExit('origin が分からない。REPO=持ち主/リポジトリ を付ける')
raw = f'https://raw.githubusercontent.com/{repo}/HEAD/dist'
orig, minor, notes = sys.argv[1], int(sys.argv[2]), sys.argv[3]
tag = f'v2.{minor}.0'
listing = os.path.join(dist, 'releases')
old = json.load(open(listing, encoding='utf-8')) if os.path.exists(listing) else []
if any(int(r['tag_name'].split('.')[1]) >= minor for r in old):
    raise SystemExit(f'{tag} is not newer than {old[0]["tag_name"]}')
os.makedirs(os.path.join(dist, tag))
plugin = os.path.join(dist, tag, 'Mana.3gx')
subprocess.run([sys.executable, '-I', os.path.join(here, 'patch_yota.py'), orig, plugin, 'Mana', repo, str(minor)], check=True)
subprocess.run([sys.executable, os.path.join(here, 'check_3gx.py'), plugin], check=True)   # needs: pip install unicorn
dictionary = os.path.join(dist, 'JPDict.bin')
if len(sys.argv) > 4: shutil.copyfile(sys.argv[4], dictionary)
assert open(dictionary, 'rb').read(4) == b'JPD1'

def asset(path, url):
    data = open(path, 'rb').read()
    return {'name': os.path.basename(path), 'size': len(data),
            'digest': 'sha256:' + hashlib.sha256(data).hexdigest(), 'browser_download_url': url}

now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
new = {'tag_name': tag, 'name': tag, 'draft': False, 'prerelease': False, 'published_at': now,
       'assets': [asset(plugin, f'{raw}/{tag}/Mana.3gx'), asset(dictionary, f'{raw}/JPDict.bin')], 'body': notes}
for name, value in (('latest', new), ('releases', ([new] + old)[:10])):
    with open(os.path.join(dist, name), 'w', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, separators=(',', ':'))
print(tag, 'ready in dist/: commit and push')
