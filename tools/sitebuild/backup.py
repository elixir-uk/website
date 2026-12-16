"""What the site shows from Baserow, published with the site as /assets/records.zip.

Why: if Baserow is down, or its token has expired, the next build downloads that file from the live site and is
published from it. Nothing is stored in this repository, and each build replaces the file, so someone who withdraws
is gone from it as soon as they are gone from the site.

  <kind>/<address>.json   members, services, projects, activities, collaborations, area, people, opportunities
  <kind>/<address>.<ext>  that record's photo or logo, when it is kept in Baserow
  grants.json, external_events.json, updates.json

It holds only what the published pages show: no emails from People, no internal notes, nobody without Public and
Consent status "Given".
"""
import datetime as dt
import functools
import hashlib
import io
import json
import os
import shutil
import zipfile

from .common import KINDS, REPORT, ROOT, fetch, to_date

# The test address; once the site moves to elixiruknode.org, GitHub forwards this there
PUBLISHED = os.environ.get('PUBLISHED_SITE', 'https://elixir-uk.github.io/website') + '/assets/records.zip'
ZIP = ROOT / 'assets/records.zip'               # written by every build, published, never committed
FOLDER = ROOT / '.cache/published-records'      # the live site's file, unpacked
PICTURE = {**{k: 'logo' for k in KINDS}, 'people': 'photo', 'opportunities': 'image'}
LISTS = {'grants': '_grants', 'external_events': '_external', 'updates': '_updates'}
DATES = ('start', 'end', 'date')


def _key(kind, r):
    return r['id'] if kind == 'people' else r['slug']


def _write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, default=str) + '\n')


def _in_baserow(src):
    return bool(src) and src.startswith('http') and 'elixiruknode.org' not in src


def save(directory, people, tables):
    """Write assets/records.zip. Run after the images have been downloaded."""
    folder = ROOT / '.cache/records'
    from .images import CACHE, OUT
    shutil.rmtree(folder, ignore_errors=True)
    missing = 0
    for kind, rows in {**directory, 'people': people, 'opportunities': tables['_opportunities']}.items():
        (folder / kind).mkdir(parents=True)
        for r in rows:
            key, rec = _key(kind, r), {k: v for k, v in r.items() if k != 'open'}   # "open" depends on today's date
            src = r.get(PICTURE[kind])
            if _in_baserow(src):
                digest = hashlib.sha1(src.encode()).hexdigest()
                svg = src.lower().split('?')[0].endswith('.svg')
                got = OUT / f'{digest[:16]}.svg' if svg else CACHE / digest
                if not got.exists():        # shown straight from Baserow, so not downloaded by the build
                    try:
                        got.write_bytes(fetch(src))
                    except Exception:
                        pass
                if got.exists():
                    ext = 'svg' if svg else src.split('?')[0].rsplit('.', 1)[-1].lower()
                    name = f'{key}.{ext if ext.isalnum() and len(ext) < 5 else "img"}'
                    shutil.copyfile(got, folder / kind / name)
                    rec['picture'] = name
                else:
                    missing += 1
            _write(folder / kind / f'{key}.json', rec)
    for name, table in LISTS.items():
        _write(folder / f'{name}.json', tables[table])
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob('*')):
            if f.is_file():
                z.write(f, f.relative_to(folder))
    if missing:
        REPORT.warn('records.zip', f'{missing} pictures could not be downloaded, so it has no file for them')


@functools.cache
def exists():
    """Download what the live site shows now. False if it has no such file yet, or can't be reached."""
    shutil.rmtree(FOLDER, ignore_errors=True)
    try:
        data = fetch(PUBLISHED, timeout=60)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(FOLDER)
    except Exception as e:
        REPORT.warn('records.zip', f'the records of the published site could not be read from {PUBLISHED} ({e})')
        return False
    if not ((FOLDER / 'people').is_dir() and (FOLDER / 'members').is_dir()):
        return False
    FOLDER.with_suffix('.zip').write_bytes(data)
    return True


def keep():
    """Built from the published records: publish the same file again."""
    shutil.copyfile(FOLDER.with_suffix('.zip'), ZIP)


def _read(path, kind=None):
    def one(rec):
        for k in DATES:
            if isinstance(rec.get(k), str):
                rec[k] = to_date(rec[k])
        return rec
    data = json.loads(path.read_text())
    if isinstance(data, list):
        return [one(r) for r in data]
    data = one(data)
    picture = data.pop('picture', None)
    if picture and (path.parent / picture).exists():
        out = ROOT / 'assets/img' / f'{kind}-{picture}'
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path.parent / picture, out)
        data[PICTURE[kind]] = f'/assets/img/{out.name}'
    return data


def load():
    """(directory, people, tables) from the published records – the same shapes as baserow.load()."""
    rows = lambda kind: sorted((_read(f, kind) for f in (FOLDER / kind).glob('*.json')), key=lambda r: r['rowId'])   # Baserow's order
    directory = {k: sorted(rows(k), key=lambda r: (r['name'].lower(), r['rowId'])) for k in ['services', 'members', 'projects', 'activities', 'collaborations', 'area']}
    opps = rows('opportunities')
    now = dt.datetime.now(dt.timezone.utc)
    for o in opps:
        o['deadline'] = dt.datetime.fromisoformat(o['deadline']) if o['deadline'] else None
        o['open'] = bool(o['deadline'] and o['deadline'] >= now)
    tables = {'_opportunities': opps, **{t: _read(FOLDER / f'{n}.json') for n, t in LISTS.items()}}
    return directory, rows('people'), tables


def check_drop(directory, people, tables):
    """Stop if a lot has vanished since the last published build: more likely an accident in Baserow
    (a field renamed, a column of ticks cleared) than a decision. On branches and laptops it only warns."""
    if not exists():
        return
    for kind, rows in {**directory, 'people': people, 'opportunities': tables['_opportunities']}.items():
        before = {f.stem for f in (FOLDER / kind).glob('*.json')}
        gone = before - {_key(kind, r) for r in rows}
        if not gone or (rows and (len(gone) <= 3 or len(gone) <= len(before) * 0.1)):
            continue
        # People are counted, not named: build reports are public
        names = '' if kind == 'people' else ': ' + ', '.join(sorted(gone)[:10]) + (' …' if len(gone) > 10 else '')
        msg = (f'{len(gone)} of {len(before)} are no longer public since the last published build{names}. If that is right, run '
               'Actions › Build and deploy › Run workflow with "Many records were removed on purpose" ticked')
        stop = os.environ.get('GITHUB_REF') == 'refs/heads/main' and os.environ.get('ACCEPT_REMOVALS') != 'true'
        (REPORT.error if stop else REPORT.warn)(f'Baserow {kind}', msg)
