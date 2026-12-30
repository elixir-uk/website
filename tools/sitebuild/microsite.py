"""Speakers from the All Hands microsite (github.com/elixir-uk/all-hands).

When an event's programme link points at a year of the microsite, e.g.
https://elixir-uk.github.io/all-hands/2026/, the build reads that year's public data file and
adds everyone who speaks or chairs a session to the event's speakers. They are matched to our
people by the microsite id (which is a name slug, like ours) or by name; anyone without a
profile here is skipped. Speakers written in the event file are kept. If the microsite can't be
read, the build carries on with the event file's speakers and says so.
"""
import re
import unicodedata

import yaml

from .common import REPORT, fetch

YEAR_PAGE = re.compile(r'^https?://(?:elixir-uk\.github\.io/all-hands|allhands\.elixiruknode\.org)/(\d{4})/?', re.I)
DATA = 'https://raw.githubusercontent.com/elixir-uk/all-hands/main/_data/{year}.yml'


def _key(name):
    return re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()).strip()


def _session_ids(days, known):
    """Ids of listed speakers who appear anywhere in the programme – as a speaker, chair or panellist."""
    found = []

    def walk(x):
        if isinstance(x, dict):
            for i in [x.get('id')] + list(x.get('ids') or []):   # one speaker, or a talk shared by several
                if i in known and i not in found:
                    found.append(i)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(days)
    return found


def add_speakers(events, people):
    by_slug = {p['id']: p for p in people if p.get('rowId')}
    by_name = {_key(p['name']): p for p in people if p.get('rowId')}
    for e in events:
        m = YEAR_PAGE.match(e.get('programme') or '')
        if not m:
            continue
        year = m.group(1)
        try:
            data = yaml.safe_load(fetch(DATA.format(year=year))) or {}
        except Exception as err:   # network or YAML trouble: keep the event file's speakers
            REPORT.warn(e['file'], f'could not read the All Hands {year} microsite data ({err}); using the speakers in the event file')
            continue
        listed = {s['id']: s for s in data.get('speakers') or [] if isinstance(s, dict) and s.get('id')}
        added, missing = 0, []
        for sid in _session_ids(data.get('days') or [], listed):
            p = by_slug.get(sid) or by_name.get(_key(listed[sid].get('name') or ''))
            if not p:
                missing.append(listed[sid].get('name') or sid)
                continue
            if p['rowId'] not in e['speakers']:
                e['speakers'].append(p['rowId'])
                added += 1
        REPORT.note(f"{e['slug']}: {added} speakers added from the All Hands {year} microsite; "
                    f"{len(missing)} have no profile here")
