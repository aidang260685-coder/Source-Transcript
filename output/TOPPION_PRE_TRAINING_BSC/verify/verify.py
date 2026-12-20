import re
import sys
import json
import pathlib

R = pathlib.Path(__file__).resolve().parent.parent
errs = []

for f in ['docs/BA_Dev_Spec.md', 'docs/User_Guide.md', 'docs/Training_Guide.md']:
    p = R / f
    if not p.exists():
        continue
    t = p.read_text(encoding='utf-8')
    for img in re.findall(r'!\[[^\]]*\]\(([^)]+)\)', t):
        if not (R / 'docs' / img).exists():
            errs.append(f'{f}: thieu anh {img}')
    for line in t.splitlines():
        if re.match(r'^[-| ]*BR-[0-9]+', line) and not re.search(r'IMG-[0-9]+|TRANSCRIPT', line):
            errs.append(f'{f}: BR thieu nguon: {line[:60]}')

fl = json.loads((R / 'feature_list.json').read_text(encoding='utf-8'))
for s in fl['segments']:
    if s['status'] == 'verified' and not (s.get('kb_done') and s.get('graph_done')):
        errs.append(f"{s['id']}: verified nhung chua du kb/graph")

for e in errs:
    print(e)
if not errs:
    print('OK')
sys.exit(1 if errs else 0)
