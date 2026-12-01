"""Takes every file linked from a People row out of assets/uploads and keeps it off the copy list.
Profile photos are personal data: they live in Baserow only, never in the repository.
Prints the file names it removed. Reads Baserow with the read-only BASEROW_TOKEN.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sitebuild.baserow import read_tables  # noqa: E402
from sitebuild.common import clean_file_name  # noqa: E402

OLD = re.compile(r'https?://(?:www\.)?elixiruknode\.org/wp-content/uploads/[^\s"\'()<>\]\\]+')
tables = read_tables()
if not tables:
    sys.exit('Baserow could not be read – nothing done.')
names = {clean_file_name(re.sub(r'[.,;:]+$', '', u).rsplit('/', 1)[-1]) for u in OLD.findall(json.dumps(tables['people'], ensure_ascii=False))}
excluded = ROOT / 'tools/people-files.txt'
old = set(excluded.read_text().split()) if excluded.exists() else set()
excluded.write_text('\n'.join(sorted(old | names)) + '\n')
removed = [n for n in sorted(names) if (ROOT / 'assets/uploads' / n).exists()]
for n in removed:
    (ROOT / 'assets/uploads' / n).unlink()
listed = ROOT / 'tools/old-site-files.txt'
listed.write_text('\n'.join(u for u in listed.read_text().split() if clean_file_name(u.rsplit('/', 1)[-1]) not in names) + '\n')
print(f'{len(names)} files linked from People; {len(removed)} removed from assets/uploads:')
print('\n'.join(removed))
