"""One-off: put each opportunity's picture into Baserow's Image field.

Run by hand from the Actions tab (workflow "Import images into Baserow"). Needs a Baserow token that can
update rows, stored as the GitHub secret BASEROW_IMAGES_TOKEN. Only fills empty Image cells, so a picture already there is never
replaced. Pictures are taken from the copies on the test site (assets/uploads), not from WordPress.
"""
import json
import os
import pathlib
import re
import sys

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = os.environ.get('BASEROW_URL', 'https://api.baserow.io').rstrip('/')
SITE = 'https://elixir-uk.github.io/website/assets/uploads/'
TABLE = 1075471          # Opportunities
DRY = os.environ.get('DRY_RUN', 'true') == 'true'
token = os.environ.get('BASEROW_WRITE_TOKEN')
if not token:
    sys.exit('No BASEROW_IMAGES_TOKEN secret – nothing done.')
H = {'Authorization': f'Token {token}'}

images = json.loads((ROOT / '_data/opportunity-images.json').read_text())
rows, page = [], 1
while True:
    r = requests.get(f'{API}/api/database/rows/table/{TABLE}/', headers=H,
                     params={'user_field_names': 'true', 'size': 200, 'page': page}, timeout=60)
    r.raise_for_status()
    d = r.json(); rows += d['results']
    if not d.get('next'):
        break
    page += 1

done = skipped = 0
for row in rows:
    old_id = str(int(float(row.get('WP Post ID') or 0))) if row.get('WP Post ID') else ''
    src = images.get(old_id)
    if not src:
        continue
    title = row.get('Title') or row.get('Name') or row['id']
    if row.get('Image'):
        print(f'skip   row {row["id"]} {title!r}: already has a picture'); skipped += 1; continue
    url = SITE + re.sub(r'.*/', '', src)
    if DRY:
        print(f'would  row {row["id"]} {title!r} <- {url}'); continue
    up = requests.post(f'{API}/api/user-files/upload-via-url/', headers=H, json={'url': url}, timeout=120)
    if not up.ok:
        print(f'FAILED row {row["id"]} {title!r}: upload {up.status_code} {up.text[:200]}'); continue
    p = requests.patch(f'{API}/api/database/rows/table/{TABLE}/{row["id"]}/', headers=H,
                       params={'user_field_names': 'true'}, json={'Image': [{'name': up.json()['name']}]}, timeout=60)
    if not p.ok:
        print(f'FAILED row {row["id"]} {title!r}: update {p.status_code} {p.text[:200]}'); continue
    print(f'filled row {row["id"]} {title!r}'); done += 1
print(f'\n{"Dry run – nothing changed. " if DRY else ""}{done} filled, {skipped} already had one.')
