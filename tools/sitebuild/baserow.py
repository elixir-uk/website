"""Records and people come from Baserow, database "Website" (412171) – the single source of truth.

The build only reads. It needs BASEROW_TOKEN (a read-only database token, kept as a GitHub secret).
If Baserow can't be reached, the site is built from its own copy of the last published records (backup.py, _baserow/).

What appears on the site:
  - a record (member, service, project, community, collaborator) when Public is ticked;
  - a person when Public is ticked AND Consent status is "Given".
Thematic areas have no Public field yet: an area appears when it has a Permalink.

Long page text for a record (community pages, service pages) lives in the repository as
_records/<kind>/<slug>.md, edited like stories. Without a file, the page shows Baserow's Description.

Offline work: BASEROW_SNAPSHOT=/some/folder reads <table>.json files saved there instead of the API.
Keep that folder outside the repository: it holds personal data.
"""
from urllib.parse import quote
import datetime as dt
import json
import os
import pathlib
import re
import urllib.parse
import urllib.request

from . import backup
from .common import REPORT, ROOT, SSL, plain, slugify, to_date

API = os.environ.get('BASEROW_URL', 'https://api.baserow.io').rstrip('/')
TABLES = {
    'people': 1077918, 'members': 1077919, 'opportunities': 1075471, 'collaborations': 1092322,
    'activities': 1092323, 'projects': 1092324, 'services': 1092325, 'events': 1092326,
    'area': 1092327, 'posts': 1092328, 'allocations': 1092806,
    'external_events': 1092707, 'updates': 1092706,
}
RECORDS = ROOT / '_records'
NAME_FIX = {'Management Cmte': 'Management Committee', 'Steering Cmte': 'Steering Committee'}
# Baserow link field -> the site's kind of record. People's "Activities" field is the other side of
# "Interested people", which is for the Coordination office only, so it is never read.
LINKS = {
    'Related Members': 'members', 'Related Services': 'services', 'Related Projects': 'projects',
    'Related Activities': 'activities', 'Related Collaborators': 'collaborations',
    'Related Thematic areas': 'area', 'Related Posts': 'news', 'Related Events': 'events', 'Related People': 'people',
}


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------
def _api_rows(table_id, token):
    rows, page = [], 1
    while True:
        url = f'{API}/api/database/rows/table/{table_id}/?user_field_names=true&size=200&page={page}'
        req = urllib.request.Request(url, headers={'Authorization': f'Token {token}', 'User-Agent': 'elixir-uk-site-build'})
        with urllib.request.urlopen(req, timeout=60, context=SSL) as r:
            data = json.loads(r.read().decode())
        rows += data['results']
        if not data.get('next'):
            return rows
        page += 1


def _unreadable(why):
    if backup.exists():
        REPORT.warn('baserow', f"{why}. Built from the site's own copy of the last published records instead")
    else:
        REPORT.error('baserow', f"{why}, and there is no copy in _baserow/ to build from. Nothing was published.")


def read_tables():
    """Every table the site uses, as lists of rows keyed by Baserow field name. None if Baserow can't be read."""
    snapshot = os.environ.get('BASEROW_SNAPSHOT')
    token = os.environ.get('BASEROW_TOKEN')
    out = {}
    if snapshot:
        folder = pathlib.Path(snapshot)
        for name in TABLES:
            f = folder / f'{name}.json'
            out[name] = json.loads(f.read_text()) if f.exists() else []
        REPORT.warn('baserow', f'read from the saved copy in {snapshot}, not live Baserow – never publish this build')
        return out
    if not token:
        _unreadable('BASEROW_TOKEN is not set, so records and people cannot be read. '
                    'Add it as a GitHub secret, or locally: export BASEROW_TOKEN=… (a read-only database token)')
        return None
    try:
        for name, table_id in TABLES.items():
            out[name] = _api_rows(table_id, token)
    except Exception as e:  # network down, token wrong, certificates missing
        hint = ''
        if 'CERTIFICATE' in str(e).upper():
            hint = ' – run: pip install -r tools/requirements.txt (adds the certificates Python needs)'
        elif '401' in str(e):
            hint = ' – the token was refused: check BASEROW_TOKEN'
        _unreadable(f'Baserow could not be read ({e}){hint}')
        return None
    REPORT.note('Records and people read from Baserow: ' + ', '.join(f'{len(v)} {k}' for k, v in out.items()))
    return out


# ---------------------------------------------------------------------------
# Field helpers
# ---------------------------------------------------------------------------
def val(x):
    """A Baserow value as plain Python: select options become their label, links their row ids."""
    if isinstance(x, dict):
        return x.get('value')
    return x


def labels(x):
    return [i.get('value') for i in (x or []) if isinstance(i, dict) and i.get('value')]


def funder_names(x):
    """Funder is a multiple select on Projects (a project can have more than one, e.g. European Commission and
    IMI) and text elsewhere; either way it reads as one line: 'European Commission and IMI'."""
    if isinstance(x, list):
        names = labels(x)
        return ' and '.join([', '.join(names[:-1]), names[-1]]) if len(names) > 1 else (names[0] if names else '')
    return text(x)


def ids(x):
    return [i['id'] for i in (x or []) if isinstance(i, dict) and 'id' in i]


def text(x):
    return str(val(x) or '').strip()


def number(x):
    try:
        return int(float(val(x)))
    except (TypeError, ValueError):
        return None


def old_slug(url):
    """The last part of an address: https://elixiruknode.org/members/cardiff-university/ -> cardiff-university.
    A bare slug (cardiff-university) comes back unchanged."""
    path = urllib.parse.urlparse(text(url)).path.strip('/')
    return path.split('/')[-1] if path else ''


def permalink(r, old='WP URL'):
    """A row's fixed web address. "Permalink" holds it; while a table still has the old WordPress field, that is read
    as a fallback. Either a full address or just the last part (elead-2-0) works."""
    return old_slug(r.get('Permalink')) or old_slug(r.get(old))


def html_text(s):
    """Baserow's rich text is Markdown-ish; the record pages print HTML."""
    s = text(s)
    if not s:
        return ''
    if '<' in s and '>' in s:
        return s
    import markdown
    return markdown.markdown(s)


def long_text(kind, slug):
    f = RECORDS / kind / f'{slug}.md'
    if not f.exists():
        return ''
    raw = f.read_text()
    m = re.match(r'^---\n.*?\n---\n?(.*)$', raw, re.S)
    body = (m.group(1) if m else raw).strip()
    import markdown
    return markdown.markdown(body, extensions=['extra']) if body else ''


# ---------------------------------------------------------------------------
# Mapping rows to the shapes the site uses
# ---------------------------------------------------------------------------
NAME_FIELD = {'members': 'Organisation name', 'projects': 'Title'}
EXCERPT_MAX = 260   # an "Excerpt" longer than this is really a description: cards use its first sentence instead
LONG_EXCERPTS = []
LOGO_FIELD = {'members': 'Logo URL'}


class Mapper:
    def __init__(self, tables):
        self.t = tables
        # Row id -> slug for every linkable table, so links between records use the site's addresses
        self.slugs = {}
        for kind, table in [('members', 'members'), ('services', 'services'), ('projects', 'projects'),
                            ('activities', 'activities'), ('collaborations', 'collaborations'), ('area', 'area')]:
            self.slugs[kind] = {r['id']: self.slug(kind, r) for r in tables[table]}
        # Stories and events live in the repository: Baserow's Posts/Events rows are matched by their permalink
        self.slugs['news'] = {r['id']: permalink(r) for r in tables['posts'] if permalink(r)}
        self.slugs['events'] = {r['id']: permalink(r) for r in tables['events'] if permalink(r)}
        self.people_slugs = {r['id']: self.person_slug(r) for r in tables['people']}
        self.person_rows = {r['id']: r for r in tables['people']}
        self.shown_people = {r['id'] for r in tables['people'] if self.person_shown(r)}
        self.shown = {kind: {r['id'] for r in tables[kind] if self.record_shown(kind, r)}
                      for kind in ['members', 'services', 'projects', 'activities', 'collaborations', 'area']}
        for kind, shown in self.shown.items():
            self.one_each(kind, [r for r in tables[kind] if r['id'] in shown], self.slugs[kind], lambda r: self.name(kind, r))
        self.one_each('people', [r for r in tables['people'] if r['id'] in self.shown_people], self.people_slugs)

    @staticmethod
    def one_each(kind, rows, slugs, name=None):
        """Two public rows with the same address (a duplicate row, usually) must not stop the whole site: the one with a
        Permalink keeps it, the other gets its row number added, and the build summary asks for a fix."""
        seen = {}
        for r in sorted(rows, key=lambda r: (not (permalink(r) or permalink(r, 'WP profile URL')), r['id'])):
            slug = slugs[r['id']]
            if slug in seen:
                slugs[r['id']] = f"{slug}-{r['id']}"
                who = f'"{name(r)}"' if name else 'two people'
                REPORT.warn(f'Baserow {kind}', f'rows {seen[slug]} and {r["id"]} share the address /{slug}/ ({who}), so row {r["id"]} is at '
                            f'/{slugs[r["id"]]}/ for now – untick Public on the duplicate, or give it its own Permalink')
            seen.setdefault(slug, r['id'])

    def name(self, kind, r):
        return text(r.get(NAME_FIELD.get(kind, 'Name')))

    def slug(self, kind, r):
        return permalink(r) or slugify(self.name(kind, r))

    def person_slug(self, r):
        return permalink(r, 'WP profile URL') or slugify(text(r.get('Name')))

    @staticmethod
    def person_shown(r):
        return bool(r.get('Public')) and text(r.get('Consent status')) == 'Given'

    @staticmethod
    def record_shown(kind, r):
        if kind == 'projects' and r.get('Coordination office grant'):
            return False
        if kind == 'area':
            return bool(permalink(r))
        return bool(r.get('Public'))

    def related(self, r, skip=()):
        out = {}
        for field, kind in LINKS.items():
            if field in skip or field not in r:
                continue
            if kind == 'people':
                slugs = [self.people_slugs[i] for i in ids(r[field]) if i in self.shown_people]
            elif kind in ('news', 'events'):
                slugs = [self.slugs[kind][i] for i in ids(r[field]) if i in self.slugs[kind]]
            else:
                slugs = [self.slugs[kind][i] for i in ids(r[field]) if i in self.shown[kind]]
            if slugs:
                out.setdefault(kind, [])
                out[kind] += [s for s in slugs if s not in out[kind]]
        return out

    # -- records --------------------------------------------------------
    def record(self, kind, r):
        slug = self.slugs[kind][r['id']]
        excerpt = plain(text(r.get('Excerpt')))
        description = html_text(r.get('Description'))
        if len(excerpt) > EXCERPT_MAX:
            LONG_EXCERPTS.append(f'{self.name(kind, r)} ({len(excerpt)} characters)')
            description = description or html_text(r.get('Excerpt'))
            excerpt = ''
        body = long_text(kind, slug) or description
        tags, status, start, end, join, funder, funders, programme = [], '', None, None, '', '', [], ''
        lead_people = []
        if kind == 'services':
            status = text(r.get('Status of service'))
            tags = [status] + labels(r.get('Other recognitions')) + labels(r.get('Activity themes'))
            start = to_date(text(r.get('Year service selected')) or None)
        elif kind == 'projects':
            tags = labels(r.get('Types of project')) + ([text(r.get('Status of project'))] if text(r.get('Status of project')) else [])
            start, end = to_date(text(r.get('Start date')) or None), to_date(text(r.get('End date')) or None)
            funder = funder_names(r.get('Funder'))
            funders = labels(r.get('Funder')) if isinstance(r.get('Funder'), list) else ([funder] if funder else [])
            programme = text(r.get('Programme'))
        elif kind == 'activities':
            tags = labels(r.get('Types of activity')) + ([text(r.get('Engagement level'))] if text(r.get('Engagement level')) else []) + labels(r.get('Activity themes'))
            status = text(r.get('Activity status')) or 'Active'
            join = text(r.get('Join-in link'))
            lead_people = [self.people_slugs[i] for i in ids(r.get('Activity leads')) if i in self.shown_people]
        elif kind == 'members':
            start = to_date(text(r.get('Year membership started')) or None)
        related = self.related(r, skip=('Activity leads',) + (('Related Members', 'Related Collaborators') if kind == 'activities' else ()))
        if kind == 'activities':
            # Communities follow people: their organisations come from everyone linked (leads and people), taken from
            # each person's current affiliation – including people without consent, who are never shown themselves.
            people = {i for f in ('Related People', 'Activity leads') for i in ids(r.get(f))}
            for field, okind in (('Related Members', 'members'), ('Related Collaborators', 'collaborations')):
                orgs = [self.slugs[okind][o] for i in people for o in ids(self.person_rows.get(i, {}).get(field)) if o in self.shown[okind]]
                if orgs:
                    related[okind] = sorted(set(orgs))
        return {
            'rowId': r['id'], 'slug': slug, 'name': self.name(kind, r),
            'website': text(r.get('Project website' if kind == 'projects' else 'Website')),
            'logo': text(r.get('Logo URL')),
            'summary': excerpt or plain(description)[:220], 'excerpt': excerpt, 'body': body,
            'tags': [x for x in tags if x], 'status': status, 'start': start, 'end': end, 'joinLink': join, 'funder': funder,
            'funders': funders, 'programme': programme,
            'funder_page': text(r.get('CORDIS link')) if kind == 'projects' else '',
            'budget': _num(r.get('Total budget')) if kind == 'projects' else None,
            'share': _num(r.get('ELIXIR-UK share')) if kind == 'projects' else None,
            'currency': text(r.get('Budget currency')) if kind == 'projects' else '',
            'contact': text(r.get('Email')) if kind == 'activities' else '',
            'leads': lead_people,
            'location': _location(r) if kind == 'members' else None,
            'related': related,
            'display': {'hide': [], 'show': []}, 'about': {},
        }

    def records(self, kind):
        rows = [r for r in self.t[kind] if r['id'] in self.shown[kind]]
        return sorted((self.record(kind, r) for r in rows), key=lambda x: (x['name'].lower(), x['rowId']))

    # -- people ---------------------------------------------------------
    def person(self, r):
        member = next((self.slugs['members'][i] for i in ids(r.get('Related Members')) if i in self.shown['members']), None)
        collab = next((self.slugs['collaborations'][i] for i in ids(r.get('Related Collaborators')) if i in self.shown['collaborations']), None)
        names = {**{s: n for s, n in ((self.slugs['members'][x['id']], self.name('members', x)) for x in self.t['members'])},
                 **{s: n for s, n in ((self.slugs['collaborations'][x['id']], self.name('collaborations', x)) for x in self.t['collaborations'])}}
        photo = text(r.get('Photo URL'))
        files = r.get('Profile photo') or []
        if files and isinstance(files[0], dict) and files[0].get('url'):
            photo = files[0]['url']  # the original; the build resizes it (Baserow's thumbnails are cropped)
        elif 'elixiruknode.org' in photo and r.get('Public') and text(r.get('Consent status')) == 'Given':
            REPORT.warn('people', f'{text(r.get("Name"))}: photo still comes from the old site – add it to "Profile photo"')
        elif 'drive.google.com' in photo:
            REPORT.warn('people', f'{text(r.get("Name"))}: Photo URL is a Google Drive link, which can\'t be shown – add the photo to "Profile photo"')
            photo = ''
        leads = [self.slugs['activities'][i] for i in ids(r.get('Activity leads')) if i in self.shown['activities']]
        related = self.related(r)
        related.pop('people', None)
        return {
            'id': self.people_slugs[r['id']], 'rowId': r['id'],
            'honorific': text(r.get('Prefix')),
            'name': re.sub(r'^(Dr|Prof|Professor)\.?\s+', '', text(r.get('Name')), flags=re.I),
            'leads': leads, 'email': None,
            'role': plain(text(r.get('UK Node Role'))),
            'institution': names.get(member) or names.get(collab) or '',
            'institutionSlug': member or collab,
            'institutionKind': 'members' if member else 'collaborations' if collab else None,
            'bio': re.sub(r'\s+', ' ', plain(text(r.get('Description')))),
            'orcid': text(r.get('ORCID ID')) or None, 'website': text(r.get('Website')) or None,
            'linkedin': text(r.get('LinkedIn')) or None, 'photo': photo or None,
            'governance': [NAME_FIX.get(g, g) for g in labels(r.get('Governance roles'))],
            'status': text(r.get('Status')),
            'related': related,
        }

    def people(self):
        rows = [r for r in self.t['people'] if r['id'] in self.shown_people]
        return heads_titled([self.person(r) for r in rows])


def heads_titled(people):
    """Everyone in the Heads of Node governance group gets the same title first in their role line,
    whatever their "UK Node Role" says: "Joint Head of Node" when there are several, "Head of Node" otherwise."""
    heads = [p for p in people if 'Heads of Node' in p['governance']]
    title = 'Joint Head of Node' if len(heads) > 1 else 'Head of Node'
    for p in heads:
        rest = [x.strip() for x in p['role'].split(',') if x.strip() and 'head of node' not in x.lower()]
        p['role'] = ', '.join([title, *rest])
    return people


# ---------------------------------------------------------------------------
# Coordination office grants (About page, "How we are funded")
# ---------------------------------------------------------------------------
OLD_OPP_IMAGES = json.loads((ROOT / '_data/opportunity-images.json').read_text()) if (ROOT / '_data/opportunity-images.json').exists() else {}


def files(x):
    """A Baserow file field -> the files' web addresses."""
    return [f.get('url') for f in (x or []) if isinstance(f, dict) and f.get('url')]


def _num(x):
    try:
        return float(x) if x not in (None, '') else None
    except (TypeError, ValueError):
        return None


def _money(s):
    try:
        return float(re.sub(r'[^0-9.]', '', text(s)) or 'x')
    except ValueError:
        return None


def _gtr(ref):
    """The grant's record on UKRI Gateway to Research. Research council references have slashes (BB/X011100/1,
    BBS/E/T/000GP081); newer UKRI-style ones (UKRI1384) are not always listed there yet, so they get no link."""
    return f"https://gtr.ukri.org/projects?ref={quote(ref, safe='')}" if '/' in ref else ''


def _location(r):
    """A member's place on the map, from the City, Latitude and Longitude fields. None until all three are filled in."""
    city, lat, lon = text(r.get('City')), _num(r.get('Latitude')), _num(r.get('Longitude'))
    return {'city': city, 'lat': lat, 'lon': lon} if city and lat is not None and lon is not None else None


def grants(tables):
    """Projects rows with "Coordination office grant" ticked, newest first. They never appear as projects.
    The title links to the row's Project website when there is one; each reference links to Gateway to Research.
    Rows titled "Name – part" with the same Name are shown as one line (e.g. the seven Delivering ELIXIR-UK grants).
    The wording under a title is added in prepare.py from _data/funding.yml, keyed by the title shown."""
    rows = [r for r in tables['projects'] if r.get('Coordination office grant')]
    groups = {}
    for r in rows:
        title = re.sub(r'\s*\(\d{4}[–-]\d{4}\)\s*$', '', text(r.get('Title')))
        dashed = ' – ' in title and ':' not in title.split(' – ')[0]
        groups.setdefault(title.split(' – ')[0] if dashed else ('row', r['id']), []).append((title, r))
    out = []
    for key, items in groups.items():
        rs = [r for _, r in items]
        starts = [to_date(text(r.get('Start date')) or None) for r in rs]
        ends = [to_date(text(r.get('End date')) or None) for r in rs]
        starts, ends = [d for d in starts if d], [d for d in ends if d]
        first, last = (min(starts).year if starts else None), (max(ends).year if ends else None)
        values = [_num(r.get('Total budget')) or _money(r.get('Budget')) for r in rs]
        total = round(sum(v for v in values if v)) if any(values) else None
        refs = sorted(text(r.get('Grant reference')) for r in rs if text(r.get('Grant reference')))
        site = next((text(r.get('Project website')) for r in rs if text(r.get('Project website'))), '')
        funders = sorted({funder_names(r.get('Funder')) for r in rs if funder_names(r.get('Funder'))})
        title = key if len(items) > 1 else items[0][0]
        out.append({
            'years': '–'.join(str(y) for y in dict.fromkeys([first, last]) if y),
            'title': title, 'href': site, 'funder': ', '.join(funders),
            'refs': [{'ref': x, 'href': _gtr(x)} for x in refs],
            'value': (f'£{total:,}' + (' in total' if len(items) > 1 else '')) if total else '',
            '_start': min(starts) if starts else None, '_total': total or 0,
        })
    out.sort(key=lambda g: (g['_start'] or to_date('1900-01-01'), g['_total']), reverse=True)
    for g in out:
        del g['_start'], g['_total']
    return out


# ---------------------------------------------------------------------------
# Opportunities (calls, bursaries, awards) – /opportunities/ and /opportunity/<name>/
# ---------------------------------------------------------------------------
def opportunities(tables, mapper):
    """Public rows. Open until the deadline passes; then listed as past. Long text: _records/opportunities/<name>.md,
    else Baserow's "Initial description".

    The deadline is kept like external events: "Deadline to apply" is a date, "Deadline time" the time as the call gives
    it (empty means 23:59), "Time zone" where that time applies (empty means UK time). Nothing is converted on entry.

    Which calls get a page of their own: our own calls (any type but External call), calls that had a WordPress page,
    and other organisations' calls with a Summary in Baserow or a write-up in _records/opportunities/<name>.md. An
    external call with neither is a card that links straight to the call, like an external event: a page with nothing
    of ours on it adds a click and competes with the funder's own page. The form says so beside the Summary field."""
    import datetime as dt
    from zoneinfo import ZoneInfo
    legacy = json.loads((ROOT / '_data/opportunity-addresses.json').read_text())
    uk = ZoneInfo('Europe/London')
    now = dt.datetime.now(uk)
    out, seen = [], {}
    for r in tables['opportunities']:
        if not r.get('Public'):
            continue
        title = text(r.get('Title'))
        old_id = number(r.get('WP Post ID'))
        slug = legacy.get(str(old_id)) if old_id else None
        slug = slug or slugify(title)
        if slug in seen:
            REPORT.warn('Baserow opportunities', f'"{title}" and "{seen[slug]}" share the address /opportunity/{slug}/, so row {r["id"]} '
                        f'is at /opportunity/{slug}-{r["id"]}/ for now – untick Public on the duplicate, or rename one')
            slug = f'{slug}-{r["id"]}'
        seen[slug] = title
        zone = text(r.get('Time zone')) or 'Europe/London'
        deadline = None
        raw = text(r.get('Deadline to apply'))
        if raw and 'T' in raw:                 # the field still holds a time (before the split): a moment, read in UK time
            deadline = dt.datetime.fromisoformat(raw.replace('Z', '+00:00')).astimezone(uk)
        elif raw:
            hhmm = text(r.get('Deadline time')).replace('.', ':').strip() or '23:59'
            if not re.fullmatch(r'([01]?\d|2[0-3]):[0-5]\d', hhmm):
                REPORT.warn('Baserow opportunities', f'"{title}": Deadline time "{hhmm}" is not a 24-hour HH:MM time, so 23:59 is used')
                hhmm = '23:59'
            h, m = (int(x) for x in hhmm.split(':'))
            day = to_date(raw[:10])
            deadline = dt.datetime(day.year, day.month, day.day, h, m, tzinfo=ZoneInfo(zone))
        record = long_text('opportunities', slug)
        summary = html_text(r.get('Summary') or r.get('Initial description'))   # "Initial description" until the field is renamed
        body = record or summary
        apply = text(r.get('Application form URL'))
        page = text(r.get('Opportunity type')) != 'External call' or bool(old_id) or bool(record) or bool(plain(summary).strip())
        if not page and not apply.startswith(('https://', 'http://')):
            REPORT.warn('Baserow opportunities', f'"{title}" is an external call with no "Application form URL", so it keeps a page of its own')
            page = True
        out.append({
            'rowId': r['id'], 'slug': slug, 'title': title,
            'type': text(r.get('Opportunity type')), 'deadline': deadline,
            'open': bool(deadline and deadline >= now),
            'funder': funder_names(r.get('Offered by') or r.get('Funder')), 'amount': text(r.get('Funding amount')),
            'duration': text(r.get('Funding duration')), 'frequency': text(r.get('Frequency')),
            'apply': apply, 'page': page, 'timezone': zone,
            # Baserow's Image file field; until it is filled, the picture the WordPress page had (copied into assets/uploads)
            'image': (files(r.get('Image')) or [None])[0] or OLD_OPP_IMAGES.get(str(old_id or '')),
            'excerpt': plain(text(r.get('Excerpt'))) if len(plain(text(r.get('Excerpt')))) <= EXCERPT_MAX else '', 'body': body,
            'related': mapper.related(r),
        })
    no_deadline = [o['title'] for o in out if not o['deadline']]
    if no_deadline:
        REPORT.warn('Baserow opportunities', f'no "Deadline to apply", so listed as past: {"; ".join(no_deadline)}')
    return out


# ---------------------------------------------------------------------------
# External events (other organisations' events we advertise) and quick updates from the community
# ---------------------------------------------------------------------------
def external_events(tables):
    """Public rows with a start. Other organisations' events: they link to the organiser's own page, and we never make
    a page for them. Start and end are typed as the clock reads where the event takes place, with its Time zone, and
    shown that way, like our events. Details is our internal note on who went, so it is never shown: the card uses Excerpt."""
    from zoneinfo import ZoneInfo
    out = []
    for r in tables.get('external_events', []):
        if not r.get('Public'):
            continue
        zone = text(r.get('Time zone')) or 'Europe/London'
        tz = ZoneInfo(zone)

        def moment(value):
            v = text(value)
            if not v:
                return None
            if 'T' not in v:                       # a date with no time
                return dt.datetime.combine(to_date(v), dt.time(0, 0), tzinfo=tz)
            # Start date and End date are set to UTC for everyone in Baserow, so the clock time stored is the one
            # typed: the time where the event takes place. It is read as that time in the event's own zone.
            return dt.datetime.fromisoformat(v.replace('Z', '+00:00')).replace(tzinfo=tz)
        a, b = moment(r.get('Start date')), moment(r.get('End date'))
        if not a:
            continue
        timed = (a.hour, a.minute) != (0, 0) or (b and (b.hour, b.minute) != (0, 0))
        fmt = text(r.get('Format'))
        where = 'Online' if fmt == 'Online' else ', '.join(x for x in [text(r.get('Venue')), text(r.get('City')), text(r.get('Country'))] if x)
        if fmt == 'Hybrid':
            where = (where + ' and online') if where else 'Hybrid'
        url = text(r.get('URL'))
        out.append({'title': text(r.get('Title')), 'start': a.date(), 'end': b.date() if b and b.date() != a.date() else None,
                    'startTime': f'{a:%H:%M}' if timed else '', 'endTime': f'{b:%H:%M}' if timed and b else '',
                    'timezone': zone, 'host': text(r.get('Host / organiser')), 'role': text(r.get('ELIXIR-UK role')) or 'Recommended',
                    'where': where, 'url': url if url.startswith(('https://', 'http://')) else '',
                    'summary': text(r.get('Excerpt'))})
    missing = [e['title'] for e in out if not e['url']]
    if missing:
        REPORT.warn('Baserow external events', 'public but no web address, so they can\'t be linked: ' + '; '.join(missing))
    return out


def updates(tables, mapper=None):
    """Public quick updates, newest first. Link is where the update points; without one it stays on the news page."""
    out = []
    for r in tables.get('updates', []):
        d = to_date(text(r.get('Date')) or None)
        if not r.get('Public') or not d:
            continue
        link = text(r.get('Link'))
        linked = lambda field, kind: [mapper.slugs[kind][i] for i in ids(r.get(field)) if mapper and i in mapper.shown[kind]]
        out.append({'id': r['id'], 'title': text(r.get('Title')), 'date': d, 'text': plain(html_text(r.get('Details'))),
                    'link': link if link.startswith(('https://', 'http://', '/')) else '',
                    'activities': linked('Activities', 'activities'), 'members': linked('Members', 'members'),
                    'source': text(r.get('Source'))})
    return sorted(out, key=lambda u: u['date'], reverse=True)


def first_line(s, limit=200):
    s = plain(s)
    return s if len(s) <= limit else s[:limit].rsplit(' ', 1)[0] + '…'


def load():
    """(directory, people, tables) from Baserow; from the site's own copy if Baserow can't be read; or
    (None, None, None) if there is no copy either. tables['_source'] says which: 'baserow' or 'copy'."""
    tables = read_tables()
    if tables is None:
        if not backup.exists():
            return None, None, None
        directory, people, tables = backup.load()
        tables['_source'] = 'copy'
        return directory, people, tables
    m = Mapper(tables)
    directory = {kind: m.records(kind) for kind in ['services', 'members', 'projects', 'activities', 'collaborations', 'area']}
    people = m.people()
    tables['_opportunities'] = opportunities(tables, m)
    tables['_external'] = external_events(tables)
    tables['_updates'] = updates(tables, m)
    tables['_grants'] = grants(tables)
    tables['_source'] = 'baserow'
    backup.check_drop(directory, people, tables)
    # Safeguard: a shown record without a Permalink takes its address from its name, so renaming it would break links.
    drifting = [f'{kind}: {m.name(kind, r)} ({m.slugs[kind][r["id"]]})'
                for kind in ['members', 'services', 'projects', 'activities', 'collaborations']
                for r in tables[kind] if r['id'] in m.shown[kind] and not permalink(r)]
    if drifting:
        REPORT.warn('Baserow permalinks', f'{len(drifting)} public records have no Permalink, so their address changes if the name does – '
                    'copy the address shown into Permalink: ' + '; '.join(drifting))
    # Safeguard: a public project should show some UK involvement – a member, a person or an allocation row.
    # Rows kept only for comparison (other Nodes' projects) must stay unticked.
    allocated = {i for a in tables.get('allocations', []) for i in ids(a.get('Project'))}
    lonely = [m.name('projects', r) for r in tables['projects'] if r['id'] in m.shown['projects']
              and not ids(r.get('Related Members')) and not ids(r.get('Related People')) and r['id'] not in allocated]
    if lonely:
        REPORT.warn('Baserow projects', f'{len(lonely)} public projects have no UK member, person or allocation row – untick Public if UK members weren\'t involved: ' + '; '.join(lonely))
    hidden = sum(1 for r in tables['people'] if r.get('Public') and r['id'] not in m.shown_people)
    if LONG_EXCERPTS:
        REPORT.warn('Baserow', f'{len(LONG_EXCERPTS)} excerpts are longer than {EXCERPT_MAX} characters, so cards show the first sentence instead: ' + '; '.join(LONG_EXCERPTS))
    REPORT.note(f'{len(people)} people shown (Public and consent given)' + (f'; {hidden} ticked Public but without consent "Given" are left out' if hidden else ''))
    return directory, people, tables
