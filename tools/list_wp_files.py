"""Lists every WordPress upload the site still uses – in the repository and in Baserow – into
tools/wp-asset-list.txt, so the "Copy WordPress files into the site" job can copy them all.
Reads Baserow with the build's read-only BASEROW_TOKEN.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sitebuild.baserow import read_tables  # noqa: E402

WP = re.compile(r'https?://(?:www\.)?elixiruknode\.org/wp-content/uploads/[^\s"\'()<>\]\\]+')
found = set()
for folder in ['collections', '_records', '_data', '_includes', '_layouts', '_webpages']:
    for p in (ROOT / folder).rglob('*'):
        if p.is_file() and p.suffix in ('.md', '.html', '.yml', '.json', '.txt'):
            found |= set(WP.findall(p.read_text(errors='ignore')))
for p in ROOT.glob('*.md'):
    found |= set(WP.findall(p.read_text(errors='ignore')))
tables = read_tables() or {}
# People's files are personal data and never copied (tools/remove_people_photos.py)
found |= set(WP.findall(json.dumps({k: v for k, v in tables.items() if k != 'people'}, ensure_ascii=False)))
found = {re.sub(r'[.,;:]+$', '', u) for u in found}
listed = ROOT / 'tools/wp-asset-list.txt'
old = set(listed.read_text().split()) if listed.exists() else set()
listed.write_text('\n'.join(sorted(old | found)) + '\n')
print(f'{len(found)} WordPress files in use; {len(found - old)} new to copy')
