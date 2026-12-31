"""Shared helpers: paths, settings, text and date formatting, and the build report."""
import datetime as dt
import html
import json
import os
import pathlib
import re
import ssl
import unicodedata
import urllib.request
from zoneinfo import ZoneInfo

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / '_data'
GEN = DATA / 'gen'                    # everything this step writes for the templates (not committed)
STUBS = ROOT / 'collections'          # generated page stubs go in collections/_<kind>/ (not committed)
CONFIG = yaml.safe_load((ROOT / '_config.yml').read_text())
BASEURL = os.environ.get('BASEURL', CONFIG.get('baseurl', '') or '').rstrip('/')
UK = ZoneInfo('Europe/London')
TODAY = dt.datetime.now(UK).date()

KINDS = ['services', 'members', 'projects', 'activities', 'collaborations', 'area']


def load_json(path):
    return json.loads(pathlib.Path(path).read_text())


def write_json(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=None, separators=(',', ':'), default=str))


# ---------------------------------------------------------------------------
# Problems found while preparing the data.
# Errors stop the build (the site would be wrong); warnings are listed in the build summary.
# ---------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.errors, self.warnings, self.notes = [], [], []

    def error(self, where, msg):
        self.errors.append(f'{where}: {msg}')

    def warn(self, where, msg):
        self.warnings.append(f'{where}: {msg}')

    def note(self, msg):
        self.notes.append(msg)


REPORT = Report()


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------
def slugify(s: str) -> str:
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'(^-|-$)', '', re.sub(r'[^a-z0-9]+', '-', s.lower()))


def t(s) -> str:
    """Plain text ready to print in HTML: entities decoded once, then escaped once."""
    return html.escape(html.unescape(str(s or '')), quote=True)


def plain(s) -> str:
    """Plain text without escaping, for JSON-LD and lengths."""
    return html.unescape(re.sub(r'<[^>]+>', ' ', str(s or ''))).replace('\xa0', ' ').strip()


def first_sentence(s: str, limit: int = 220) -> str:
    """First full sentence(s) of a summary, never cut mid-word."""
    s = plain(s)
    m = re.match(r'^.{20,}?[.!?](?=\s|$)', s, re.S)
    if m and len(m.group(0)) <= limit:
        return m.group(0)
    if len(s) <= limit:
        return s
    return s[: s.rfind(' ', 0, limit)] + '…'


def needs_stop(title: str) -> bool:
    """Orange full stop after display titles, unless the title already ends in punctuation."""
    return not re.search(r'[.!?…]$', plain(title))


def surname_key(name: str) -> str:
    return plain(name).split(' ')[-1].lower()


# ---------------------------------------------------------------------------
# Dates – British format, UK time
# ---------------------------------------------------------------------------
def to_date(v):
    if v is None or v == '':
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v)[:10])


def date_parts(d):
    """Every way the templates show a date, worked out once here."""
    if not d:
        return None
    return {
        'iso': d.isoformat(),
        'long': f'{d.day} {d:%B %Y}',                 # 14 October 2026
        'short': f'{d.day} {d:%b %Y}',                # 14 Oct 2026
        'day': str(d.day),
        'month': f'{d:%b}',
        'year': str(d.year),
        'weekday': f'{d:%a}',
        'full': f'{d:%A} {d.day} {d:%B %Y}',          # Wednesday 14 October 2026
    }


def date_span(start, end=None):
    """An event's dates for date blocks and lines of text, as one span when it runs over several days:
    day '25–26', month 'Nov', long '25–26 November 2026', short '25–26 Nov 2026'. Single days are unchanged."""
    p = date_parts(start)
    if not end or end == start:
        return p
    q = date_parts(end)
    if start.year != end.year:
        long, short = f"{p['long']} – {q['long']}", f"{p['short']} – {q['short']}"
        day, month = f"{start.day}–{end.day}", f"{start:%b}–{end:%b}"
    elif start.month != end.month:
        long, short = f"{start.day} {start:%B} – {end.day} {end:%B %Y}", f"{start.day} {start:%b} – {end.day} {end:%b %Y}"
        day, month = f"{start.day}–{end.day}", f"{start:%b}–{end:%b}"
    else:
        long, short = f"{start.day}–{end.day} {end:%B %Y}", f"{start.day}–{end.day} {end:%b %Y}"
        day, month = f"{start.day}–{end.day}", f"{start:%b}"
    return {**p, 'day': day, 'month': month, 'long': long, 'short': short, 'full': long,
            'weekday': f"{start:%a}–{end:%a}", 'year': str(end.year) if start.year == end.year else f"{start.year}–{end.year}"}


def event_time(d, start, end='', zone='Europe/London', end_date=None):
    """An event's time on the 24-hour clock, in the event's own time zone: '14:00 GMT' or '14:00 – 15:30 BST'
    (CET for a meeting in Lyon). GMT or BST, CET or CEST, is taken from the date. Wrapped in <time> with the exact
    moment and the zone, so the page can add the time where the visitor is when that differs (assets/js/base.js)."""
    if not (d and start):
        return ''
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(zone or 'Europe/London')

    def at(day, hhmm):
        h, m = (int(x) for x in hhmm.split(':')[:2])
        return dt.datetime(day.year, day.month, day.day, h, m, tzinfo=tz)
    a = at(d, start)
    text = f'{a:%H:%M}'
    attrs = f'datetime="{a.isoformat()}" data-zone="{zone or "Europe/London"}"'
    if end:
        b = at(end_date if end_date and end_date != d else d, end)
        if b.date() != a.date():                       # runs past midnight: say which day each time is on
            text = f"{a:%H:%M} on {a.day} {a:%b} – {b:%H:%M} on {b.day} {b:%b}"
        else:
            text = f"{a:%H:%M} – {b:%H:%M}"
        attrs += f' data-end="{b.isoformat()}"'
    return f'<time class="t-local" {attrs}>{text} {a.tzname()}</time>'


def _ssl_context():
    """Use certifi's certificates when installed: Python from python.org on a Mac has none of its own."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


SSL = _ssl_context()


def fetch(url, timeout=30):
    """Download a URL and return the bytes."""
    req = urllib.request.Request(url, headers={'User-Agent': 'elixir-uk-site-build'})
    with urllib.request.urlopen(req, timeout=timeout, context=SSL) as r:
        return r.read()


_SIZE_ENDING = re.compile(r'(-\d{2,4}x\d{2,4}|-scaled|@\d+x|-e\d{10,13})+(?=\.[A-Za-z0-9]+$)')


def clean_file_name(name):
    """A file name without the size endings the old site added (-1024x683, -scaled, @1000x)."""
    return _SIZE_ENDING.sub('', name)


# Time zones as Baserow lists them: one choice per region whose clocks always agree, named for people, not by city.
# Each maps to a zone name the code uses (summer time is worked out from the date). A zone name typed straight into
# Baserow (Europe/London) still works.
ZONES = {
    'UK, Ireland and Portugal (GMT/BST)': 'Europe/London',
    'Central Europe (CET/CEST)': 'Europe/Paris',
    'Eastern Europe (EET/EEST)': 'Europe/Helsinki',
    'Turkey (TRT)': 'Europe/Istanbul',
    'North America Eastern (ET)': 'America/New_York',
    'North America Central (CT)': 'America/Chicago',
    'North America Pacific (PT)': 'America/Los_Angeles',
    'India (IST)': 'Asia/Kolkata',
    'China and Singapore (UTC+8)': 'Asia/Singapore',
    'Japan (JST)': 'Asia/Tokyo',
    'Australia Eastern (AEST/AEDT)': 'Australia/Sydney',
    'Queensland (AEST)': 'Australia/Brisbane',
    'South Africa (SAST)': 'Africa/Johannesburg',
    'UTC': 'UTC',
}


def zone_name(label, default='Europe/London'):
    """The zone name for a Baserow Time zone choice; the default when empty or unknown (reported)."""
    from zoneinfo import ZoneInfo
    label = (label or '').strip()
    if not label:
        return default
    name = ZONES.get(label, label)
    try:
        ZoneInfo(name)
    except Exception:
        REPORT.warn('Time zones', f'"{label}" is not a time zone the site knows, so UK time is used – add it to ZONES in tools/sitebuild/common.py')
        return default
    return name
