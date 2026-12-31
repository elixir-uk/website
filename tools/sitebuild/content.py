"""Loads and checks the content files (news, events, pages) and the directory records.

Each field is checked against what the site expects. A content file that is wrong
(a missing title, a date that isn't a date, an unknown event format) stops the build with
the file name, so it is fixed before the site is published rather than shown half-empty.
"""
import datetime as dt
import re

import yaml

from .common import KINDS, REPORT, ROOT, to_date


# Agendas. In any text, a line that starts with a time begins a slot: "10:00 Title" or "10:00 – 11:30 Title".
# Everything under it, up to the next time or heading, belongs to that slot. A slot with nothing under it
# that names a break (lunch, coffee, registration…) is a short muted line. "Chair:" and "Speakers:" lines are picked out.
# Needs two or more time lines in a row of text, so an ordinary sentence starting with a time is left alone.
TIME_LINE = re.compile(r'^(\d{1,2})[:.](\d{2})(?:\s*[–-]\s*(\d{1,2})[:.](\d{2}))?\s+(\S.*)$')
BREAK = re.compile(r'\b(lunch|coffee|tea|break|breakfast|dinner|registration|arrival|end of (the )?day|close)\b', re.I)
WHO_LINE = re.compile(r'^(Chairs?|Speakers?|Panel(?:lists)?|Hosts?|Moderators?)\s*:\s*(.*)$', re.I)


def agenda(text):
    lines = text.split('\n')
    if sum(1 for l in lines if TIME_LINE.match(l.strip())) < 2:
        return text
    parts, slot = [], None          # parts: ('text', line) or ('slot', groups, detail lines)
    for line in lines:
        m = TIME_LINE.match(line.strip())
        w = WHO_LINE.match(line.strip().replace('**', ''))
        if m:
            slot = ['slot', m.groups(), []]
            parts.append(slot)
        elif slot is not None and line.lstrip().startswith('#'):
            slot = None
            parts.append(('text', line))
        elif slot is not None and w:
            label, rest = w.group(1).capitalize(), w.group(2).strip()
            slot[2] += ['', f'**{label}**' + (f' {rest}' if rest else ''), '{: .agenda__who}', '']
        elif slot is not None:
            # a list straight under a line of text needs a blank line before it to be read as a list
            if re.match(r'\s*([-*]|\d+\.)\s', line) and slot[2] and slot[2][-1].strip() and not re.match(r'\s*([-*]|\d+\.)\s', slot[2][-1]):
                slot[2].append('')
            slot[2].append(line)
        else:
            parts.append(('text', line))
    out, open_list = [], False
    for k, part in enumerate(parts):
        if part[0] == 'text':
            if open_list and part[1].strip():
                out += ['</div>', '']
                open_list = False
            out.append(part[1])
            continue
        h, m, eh, em, title = part[1]
        details = '\n'.join(part[2]).strip('\n')
        if not open_list:
            out += ['', '<div class="agenda" markdown="1">']
            open_list = True
        end = f'<span>to {int(eh):02d}:{em}</span>' if eh else ''
        out += ['', f'<div class="agenda__slot{"" if details or not BREAK.search(title) else " is-break"}" markdown="1">',
                f'<p class="agenda__time">{int(h):02d}:{m}{end}</p>',
                '<div class="agenda__body" markdown="1">', '', title.strip(), '{: .agenda__title}', '',
                details, '', '</div>', '</div>', '']
    if open_list:
        out += ['</div>', '']
    return '\n'.join(out)

FRONT = re.compile(r'^---\n(.*?)\n---\n?(.*)$', re.S)
LINK_KINDS = set(KINDS) | {'news', 'events', 'people'}
TIME = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


def read(path):
    m = FRONT.match(path.read_text())
    if not m:
        REPORT.error(path.relative_to(ROOT), 'no front matter (the block between --- lines at the top)')
        return None, ''
    try:
        data = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        REPORT.error(path.relative_to(ROOT), f'front matter is not valid YAML: {e}')
        return None, ''
    return data, m.group(2)


class Check:
    """Reads one field at a time, recording a clear error when a value is wrong."""

    def __init__(self, where, data):
        self.where, self.data = where, data

    def text(self, key, required=False, default=''):
        v = self.data.get(key)
        if v is None or v == '':
            if required:
                REPORT.error(self.where, f'"{key}" is required')
            return default
        if not isinstance(v, (str, int, float)):
            REPORT.error(self.where, f'"{key}" should be text')
            return default
        return str(v).strip()

    def date(self, key, required=False):
        v = self.data.get(key)
        if v in (None, ''):
            if required:
                REPORT.error(self.where, f'"{key}" is required (a date such as 2026-11-25)')
            return None
        try:
            return to_date(v)
        except ValueError:
            REPORT.error(self.where, f'"{key}" should be a date such as 2026-11-25, not "{v}"')
            return None

    def moment(self, key, required=False):
        """A start or end as a date plus an optional time: '2026-11-25 10:00' or '2026-11-25'."""
        v = self.data.get(key)
        if isinstance(v, dt.datetime):
            return v.date(), f'{v:%H:%M}'
        text = '' if v is None else str(v).strip()
        m = re.match(r'^(\d{4}-\d{2}-\d{2})(?:[ T](\d{1,2}:\d{2})(?::\d{2})?)?$', text)
        if not text:
            if required:
                REPORT.error(self.where, f'"{key}" is required (a date and time such as 2026-11-25 10:00)')
            return None, None
        if not m:
            REPORT.error(self.where, f'"{key}" should be a date and time such as 2026-11-25 10:00, not "{text}"')
            return None, None
        tm = m.group(2)
        return to_date(m.group(1)), (tm.zfill(5) if tm else None)

    def timezone(self, key):
        """A named time zone such as Europe/Paris. Always needed."""
        v = str(self.data.get(key) or '').strip()
        if not v:
            REPORT.error(self.where, f'"{key}" is required, for example Europe/London')
            return 'Europe/London'
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(v)
        except Exception:
            REPORT.error(self.where, f'"{key}" should be a time zone name such as Europe/London or Europe/Paris, not "{v}"')
            return 'Europe/London'
        return v

    def time(self, key):
        v = self.data.get(key)
        if v in (None, ''):
            return None
        if isinstance(v, int):          # YAML reads 09:30 as a number of minutes
            v = f'{v // 60:02d}:{v % 60:02d}'
        v = str(v).strip()
        if not TIME.match(v):
            REPORT.error(self.where, f'"{key}" should be a 24-hour time such as 09:30, not "{v}"')
            return None
        return v

    def choice(self, key, options, default):
        v = self.data.get(key, default) or default
        if v not in options:
            REPORT.error(self.where, f'"{key}" must be one of {", ".join(options)} – not "{v}"')
            return default
        return v

    def number(self, key, default=0):
        v = self.data.get(key, default)
        if v in (None, ''):
            return default
        if not isinstance(v, (int, float)):
            REPORT.error(self.where, f'"{key}" should be a number')
            return default
        return v

    def flag(self, key, default=False):
        v = self.data.get(key, default)
        return bool(v)

    def ids(self, key):
        v = self.data.get(key) or []
        if not isinstance(v, list) or not all(isinstance(x, int) for x in v):
            REPORT.error(self.where, f'"{key}" should be a list of numbers')
            return []
        return v

    def links(self, key):
        """related: – a list of record slugs per kind, e.g. members: [university-of-oxford]"""
        v = self.data.get(key) or {}
        out = {}
        if not isinstance(v, dict):
            REPORT.error(self.where, f'"{key}" should list record slugs by kind, e.g. members: [university-of-oxford]')
            return out
        for kind, slugs in v.items():
            if kind == 'keep_organisations':
                continue
            if kind not in LINK_KINDS:
                REPORT.error(self.where, f'"{key}" has an unknown kind "{kind}" (use one of {", ".join(sorted(LINK_KINDS))})')
                continue
            if isinstance(slugs, (str, int)):
                slugs = [slugs]
            out[kind] = [str(s) for s in (slugs or [])]
        return out

    def about(self):
        """The organisations the item is about: those tagged, when keep_organisations is ticked."""
        related = self.data.get('related')
        if not isinstance(related, dict) or related.get('keep_organisations') is not True:
            return {}
        return {k: v for k, v in self.links('related').items() if k in ('members', 'collaborations')}

    def group(self, key):
        """A group of fields, such as place: {venue: …, locality: …}"""
        v = self.data.get(key) or {}
        if not isinstance(v, dict):
            REPORT.error(self.where, f'"{key}" should be a group of fields')
            v = {}
        return Check(self.where, v)

    def blocks(self):
        """blocks: an optional list of page sections – text (Markdown), accordion or tabs."""
        v = self.data.get('blocks') or []
        out = []
        if not isinstance(v, list):
            REPORT.error(self.where, '"blocks" should be a list')
            return out
        for i, b in enumerate(v, 1):
            kind = (b or {}).get('type')
            if kind == 'text':
                out.append({'type': 'text', 'body': agenda(str(b.get('body') or '')), 'items': []})
            elif kind in ('accordion', 'tabs'):
                items = b.get('items') or []
                if not items:
                    REPORT.error(self.where, f'block {i} ({kind}) has no items')
                clean = []
                for j, it in enumerate(items, 1):
                    if not (it or {}).get('title'):
                        REPORT.error(self.where, f'block {i} ({kind}), item {j} has no title')
                    clean.append({'title': str((it or {}).get('title') or ''), 'body': agenda(str((it or {}).get('body') or ''))})
                out.append({'type': kind, 'body': '', 'items': clean})
            else:
                REPORT.error(self.where, f'block {i} has an unknown type "{kind}" (use text, accordion or tabs)')
        return out

    def sponsors(self):
        """sponsors: an optional list of logos – name, logo and link, with an optional tier.
        Logos in a row with the same tier are shown together, in the order written."""
        v = self.data.get('sponsors') or []
        if not isinstance(v, list):
            REPORT.error(self.where, '"sponsors" should be a list')
            return []
        groups = []
        for i, s in enumerate(v, 1):
            s = s or {}
            name, logo = str(s.get('name') or '').strip(), str(s.get('logo') or '').strip()
            if not name or not logo:
                REPORT.error(self.where, f'sponsor {i} needs a name and a logo')
                continue
            tier = str(s.get('tier') or '').strip()
            if not groups or groups[-1]['tier'] != tier:
                groups.append({'tier': tier, 'logos': []})
            groups[-1]['logos'].append({'name': name, 'logo': logo, 'link': str(s.get('link') or '').strip()})
        return groups

    def display(self):
        v = self.data.get('display') or {}
        return {'hide': list(v.get('hide') or []), 'show': list(v.get('show') or [])}


def load_news():
    out = []
    for f in sorted((ROOT / 'collections/_news').glob('*.md')):
        data, body = read(f)
        if data is None:
            continue
        c = Check(f.relative_to(ROOT), data)
        out.append({
            'slug': f.stem, 'file': str(f.relative_to(ROOT)), 'body': body,
            'title': c.text('title', required=True),
            'date': c.date('date', required=True) or dt.date(1970, 1, 1),
            'standfirst': c.text('standfirst'),
            'excerpt': c.text('excerpt', required=True),
            'category': c.choice('categories', ['News', 'Blog', 'Articles'], 'News') if data.get('categories') else c.text('category', default='News'),
            'image': c.text('image') or None,
            'related': c.links('related'),
            'about': c.about(),
            'display': c.display(),
            'blocks': c.blocks(),
        })
    return out


def load_events():
    out = []
    for f in sorted((ROOT / 'collections/_events').glob('*.md')):
        data, body = read(f)
        if data is None:
            continue
        c = Check(f.relative_to(ROOT), data)
        # Start, end and time zone are always needed; start and end are each a date and a time ('2026-11-25 10:00').
        # The dates decide what the site shows: one day – the date and its times; several days – the dates only.
        start, start_time = c.moment('start', required=True)
        end, end_time = c.moment('end', required=True)
        start = start or dt.date(1970, 1, 1)
        if end and (end, end_time or '') < (start, start_time or ''):
            REPORT.error(c.where, f'"end" ({end} {end_time or ""}) is before "start" ({start} {start_time or ""})')
        if end == start:
            end = None
            if end_time and end_time == start_time:
                REPORT.warn(c.where, 'starts and ends at the same time, so only the start is shown – correct the end')
                end_time = None
        elif end:
            start_time = end_time = None
        # Three groups in the editor: the place (only for events people go to), taking part, and files
        fmt = c.choice('format', ['online', 'in-person', 'hybrid'], 'online')
        place = c.group('place') if fmt != 'online' else Check(c.where, {})
        taking, files = c.group('taking_part'), c.group('files')
        # Organisers are linked like any other community, so the event also shows on their pages
        related, organisers = c.links('related'), [str(x) for x in data.get('organisers') or []]
        if organisers:
            related['activities'] = organisers + [x for x in related.get('activities', []) if x not in organisers]
        out.append({
            'slug': f.stem, 'file': str(f.relative_to(ROOT)), 'body': body, 'organisers': organisers,
            'title': c.text('title', required=True),
            'start': start, 'end': end,
            'startTime': start_time, 'endTime': end_time, 'timezone': c.timezone('timezone'),
            'type': c.text('type', required=True, default='Event'),
            'format': fmt,
            'status': c.choice('status', ['scheduled', 'rescheduled', 'cancelled'], 'scheduled'),
            'standfirst': c.text('standfirst', required=True),      # the excerpt
            'cost': taking.number('cost', 0), 'currency': c.text('currency', default='GBP'),
            'venue': place.text('venue'), 'street': place.text('street'), 'locality': place.text('locality'),
            'postcode': place.text('postcode'), 'country': place.text('country'),
            'registration': taking.text('registration') or None, 'programme': files.text('programme') or None,
            'recording': files.text('recording') or None, 'slides': files.text('slides') or None,
            'image': c.text('image') or None,
            'speakers': [int(x) for x in (data.get('speakers') or []) if str(x).isdigit()],  # Baserow rows
            'show_speakers': data.get('show_speakers') is not False,   # untick to list speakers only on their profiles
            'sponsors': c.sponsors(),
            'related': related, 'about': c.about(), 'display': c.display(),
            'blocks': c.blocks(),
        })
    return out


def load_webpages():
    out = []
    for f in sorted((ROOT / 'collections/_webpages').glob('*.md')):
        data, body = read(f)
        if data is None:
            continue
        c = Check(f.relative_to(ROOT), data)
        out.append({'slug': f.stem, 'body': body, 'title': c.text('title', required=True), 'description': c.text('description'), 'blocks': c.blocks()})
    return out


DIRECTORY_FIELDS = {'slug': str, 'name': str, 'website': str, 'logo': str, 'summary': str, 'excerpt': str, 'body': str,
                    'tags': list, 'status': str, 'joinLink': str, 'related': dict}


def check_directory(directory):
    """Records come from Baserow (tools/sitebuild/baserow.py). Check each has what the pages need."""
    for kind, rows in directory.items():
        for r in rows:
            where = f'Baserow {kind} [{r.get("name") or r.get("slug") or "?"}]'
            for key, typ in DIRECTORY_FIELDS.items():
                if r.get(key) is None:
                    r[key] = typ()
                elif not isinstance(r[key], typ):
                    REPORT.error(where, f'"{key}" should be {typ.__name__}')
            if not r['name']:
                REPORT.error(where, 'has no name')
            if not r['slug']:
                REPORT.error(where, 'has no Permalink and no name to make one from')
