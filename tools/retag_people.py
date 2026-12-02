"""One-off: stories and events tagged people by their old-site number. Re-tag them by their Baserow row,
the same number the CMS uses for new tags, so the old number can be retired. Reads Baserow with the
read-only BASEROW_TOKEN. Renames `speakerIds` to `speakers`.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sitebuild.baserow import read_tables  # noqa: E402

tables = read_tables()
if not tables:
    sys.exit('Baserow could not be read – nothing done.')
rows = tables['people']
old = {}
for r in rows:
    try:
        n = int(float(r.get('WP Post ID') or 0))
    except (TypeError, ValueError):
        n = 0
    if n:
        old[n] = r['id']
row_ids = {r['id'] for r in rows}
clash = set(old) & row_ids
if clash:
    sys.exit(f'Old numbers that are also row numbers, so ambiguous: {sorted(clash)} – nothing done.')

missing, changed = [], 0


def convert(match, where):
    out = []
    for x in re.findall(r'\d+', match):
        n = int(x)
        if n in old:
            out.append(old[n])
        elif n in row_ids:
            out.append(n)
        else:
            missing.append(f'{where}: {n}')
    return '[' + ', '.join(str(n) for n in dict.fromkeys(out)) + ']'


for p in sorted(ROOT.glob('collections/**/*.md')):
    raw = p.read_text()
    m = re.match(r'(---\n)(.*?\n)(---\n)', raw, re.S)
    if not m:
        continue
    fm = m.group(2)
    new = re.sub(r'^speakerIds: \[([^\]]*)\]', lambda x: 'speakers: ' + convert(x.group(1), p.name), fm, flags=re.M)
    new = re.sub(r'^speakerIds:\n((?:- .*\n)+)', lambda x: 'speakers: ' + convert(x.group(1), p.name) + '\n', new, flags=re.M)
    new = re.sub(r'^(  people:)\n((?:  - .*\n)+)', lambda x: x.group(1) + ' ' + convert(x.group(2), p.name) + '\n', new, flags=re.M)
    new = re.sub(r'^(  people: )\[([^\]]*)\]', lambda x: x.group(1) + convert(x.group(2), p.name), new, flags=re.M)
    if new != fm:
        p.write_text(m.group(1) + new + m.group(3) + raw[m.end():])
        changed += 1
print(f'{changed} files re-tagged')
if missing:
    print('Numbers with no person in Baserow (dropped):\n' + '\n'.join(missing))
