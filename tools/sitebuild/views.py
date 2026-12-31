"""What each page shows, worked out in Python so the templates only have to print it.

One function per kind of page. Every value a template uses is always present (None when empty),
so the strict templates never meet a missing field.
"""
import datetime as dt
import math
import re
import urllib.parse
from zoneinfo import ZoneInfo

from .common import BASEURL, DATA, REPORT, KINDS, TODAY, UK, date_parts, date_span, event_time, first_sentence, load_json, needs_stop, plain, slugify, surname_key, t
from .graph import LABELS, TAB_ORDER
from .images import local_asset
from .people import is_current

HOME = load_json(DATA / 'home.json')
LABELS_SVC = load_json(DATA / 'service-labels.json')
# Where each member is: Baserow's City, Latitude and Longitude fields; this file only fills the gap until they are filled in.
LOCATIONS = load_json(DATA / 'member-locations.json')
loc_of = lambda r: r.get('location') or LOCATIONS.get(r['slug'])
# For "UK nations" on the home page: member cities outside England (everywhere else counts as England)
NATION_OF_CITY = {'Belfast': 'Northern Ireland', 'Derry': 'Northern Ireland', 'Cardiff': 'Wales', 'Swansea': 'Wales', 'Aberystwyth': 'Wales', 'Bangor': 'Wales',
                  'Edinburgh': 'Scotland', 'Glasgow': 'Scotland', 'Dundee': 'Scotland', 'Aberdeen': 'Scotland', 'St Andrews': 'Scotland', 'Stirling': 'Scotland', 'Inverness': 'Scotland'}
# Project tags readers don't need: Leading becomes its own group, and how ELIXIR splits its own projects
# (Platform-led, Community-led, Strategic) is internal detail. Kept in Baserow, never shown.
HIDDEN_PROJECT_TAGS = ('Leading', 'Platform-led', 'Community-led', 'Strategic')
NAV = load_json(DATA / 'navigation.json')['items']
SINGULAR = {'services': 'Service', 'members': 'Member', 'projects': 'Project', 'activities': 'Activity', 'collaborations': 'Collaborator', 'area': 'Thematic area'}
PLURAL = {'services': 'Services', 'members': 'Members', 'projects': 'Projects', 'activities': 'Communities of practice', 'collaborations': 'Collaborations', 'area': 'Thematic areas'}
COMMUNITY_TYPES = ['Club', 'Community', 'Focus Group', 'Platform']
# Page addresses that differ from the listing page (kept from WordPress): /event/<name>/ but /events/
PATHS = {'events': 'event', 'services': 'service', 'projects': 'project', 'collaborations': 'collaborator'}


def year(d):
    return str(d.year) if d else ''


def initials(name):
    words = re.sub(r'\(.*?\)', '', plain(name)).split()
    return ''.join(w[0] for w in words)[:2].upper()


def asset(file):
    return f'/assets/uploads/{file}' if file else None


def fmt_where(e):
    if e['format'] == 'online':
        return 'Online'
    if e['format'] == 'hybrid':
        return f"Hybrid · {e['locality']}" if e['locality'] else 'Hybrid'
    return e['locality'] or 'In person'


FORMAT_LABEL = {'online': 'Online', 'in-person': 'In person', 'hybrid': 'Hybrid'}
SPELLED = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def fact(k, v):
    return {'k': k, 'v': v}


def and_more(names):
    """'UK RDM Club', 'UK RDM Club and UK Training Club', 'UK RDM Club and two others'."""
    if len(names) <= 2:
        return ' and '.join(names)
    n = len(names) - 1
    return f"{names[0]} and {SPELLED[n] if n < 10 else n} others"


def louvain(adj):
    """Groups of records that link to each other far more than to everything else (the Louvain method: move each node to the
    neighbouring group that most improves modularity, merge each group into one node, repeat). Deterministic: nodes are visited
    in sorted order. adj: {node: set of linked nodes}. Returns {node: group number}."""
    level = {n: {m: 1.0 for m in adj[n] if m != n} for n in sorted(adj)}
    members = {n: [n] for n in level}
    while True:
        two_m = sum(sum(w.values()) for w in level.values()) or 1.0
        deg = {n: sum(w.values()) for n, w in level.items()}
        group = {n: n for n in level}
        tot = dict(deg)
        moved = True
        while moved:
            moved = False
            for n in level:
                old = group[n]
                tot[old] -= deg[n]
                links_to = {}
                for m, w in level[n].items():
                    if m != n:                                   # a merged group's own links are a loop: not a link to another group
                        links_to[group[m]] = links_to.get(group[m], 0.0) + w
                best, gain = old, links_to.get(old, 0.0) - tot[old] * deg[n] / two_m
                for g, w in sorted(links_to.items(), key=lambda x: str(x[0])):
                    gg = w - tot[g] * deg[n] / two_m
                    if gg > gain + 1e-12:
                        best, gain = g, gg
                group[n] = best
                tot[best] += deg[n]
                if best != old:
                    moved = True
        if len(set(group.values())) == len(level):
            break
        merged = {}
        for n, g in group.items():
            for m, w in level[n].items():                       # links inside a group are kept, as a loop on the merged node
                h = group[m]
                merged.setdefault(g, {}).setdefault(h, 0.0)
                merged[g][h] += w
            merged.setdefault(g, {})
        members = {g: [x for n in level if group[n] == g for x in members[n]] for g in set(group.values())}
        level = {g: merged[g] for g in sorted(merged, key=str)}
    out = {}
    for i, g in enumerate(sorted(members, key=lambda g: (-len(members[g]), str(g)))):
        for n in members[g]:
            out[n] = i
    return out


def story_facts(n):
    """The facts row of a story's photo card: date, category and reading time (about 220 words a minute)."""
    return [fact('Date', date_parts(n['date'])['short']), fact('Category', t(n['category'])),
            fact('Reading', f"{max(1, round(len(all_text(n).split()) / 220))} min")]


def all_text(item):
    """The text of a story, event or page, including text inside its blocks."""
    parts = [item['body']] + [b['body'] for b in item.get('blocks', [])] + [it['body'] for b in item.get('blocks', []) for it in b['items']]
    return plain(' '.join(parts))


def md_plain(s):
    """Markdown heading text without its formatting: [link](url) -> link, **bold** -> bold."""
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)
    s = re.sub(r'\{:[^}]*\}', '', s)
    return re.sub(r'[*_`#]', '', s).strip()


def is_upcoming(e):
    return (e['end'] or e['start']) >= TODAY


class Views:
    def __init__(self, directory, news, events, people, pages, graph, images):
        self.news, self.events, self.people, self.pages, self.g, self.img = news, events, people, pages, graph, images
        self.rec = {k: {r['slug']: r for r in directory[k]} for k in KINDS}
        # Past focus groups keep their own pages but leave the lists, counts and the home page
        self.past_acts = sorted([a for a in directory['activities'] if a['status'] == 'Past'], key=lambda r: plain(r['name']).lower())
        self.d = {**directory, 'activities': [a for a in directory['activities'] if a['status'] != 'Past']}
        self.news_by = {n['slug']: n for n in news}
        self.events_by = {e['slug']: e for e in events}
        self.people_by = {p['id']: p for p in people}
        self.people_by_row = {p['rowId']: p for p in people if p.get('rowId')}
        self.current = [p for p in people if is_current(p)]
        self.news_sorted = sorted(news, key=lambda n: n['date'], reverse=True)
        self.upcoming = sorted([e for e in events if is_upcoming(e)], key=lambda e: e['start'])

    # ------------------------------------------------------------------ building blocks
    def href(self, kind, slug):
        """A record's address – the same as on the WordPress site, so links and search rankings carry over."""
        if kind == 'news':
            n = self.news_by[slug]
            return f"/{slugify(n['category'])}/{n['date'].year}/{slug}/"
        return f'/{PATHS.get(kind, kind)}/{slug}/'

    def icon(self, r):
        """Community or platform icon (always an SVG copied into the repo)."""
        return {'src': local_asset(r['logo']) if r['logo'] else None, 'letter': plain(r['name'])[:1]}

    def person(self, p, email=False):
        """One person in a list: photo, name, organisation or role."""
        return {
            'href': f"/people/{p['id']}/", 'name': t(p['name']), 'honorific': t(p['honorific']),
            'role': t(p['role']), 'institution': t(p['institution']),
            'sub': t(p['institution'] or p['role']),
            'photo': self.img.get(p['photo'], 'person'), 'initials': initials(p['name']),
            'email': p['email'] if email else None,
        }

    def card(self, kind, slug):
        """Display details for any record, so related items can be shown as the right kind of card."""
        if kind == 'news':
            n = self.news_by.get(slug)
            if not n:
                return None
            return {'kind': kind, 'style': 'story', 'href': self.href('news', slug), 'title': t(n['title']), 'image': self.img.get(n['image'], 'photo'),
                    'initials': '', 'date': date_parts(n['date']), 'meta': t(n['category']), 'text': t(first_sentence(n['excerpt'], 180)),
                    # as a photo card (_includes/photo-card.html), like the stories on News and stories
                    'external': False, 'format': None, 'format_slug': None, 'disc': None, 'sum': t(n['excerpt']), 'facts': story_facts(n)}
        if kind == 'events':
            e = self.events_by.get(slug)
            if not e:
                return None
            return {'kind': kind, 'style': 'event', 'href': self.href('events', slug), 'title': t(e['title']), 'image': None, 'initials': '',
                    'date': date_span(e['start'], e['end']), 'meta': t(f"{e['type']} · {'Hybrid' if e['format'] == 'hybrid' else 'Online' if e['format'] == 'online' else e['locality'] or 'In person'}"), 'text': None}
        if kind == 'people':
            p = self.people_by.get(slug)
            if not p or not is_current(p):
                return None
            return {'kind': kind, 'style': 'person', 'href': f'/people/{slug}/', 'title': t(p['name']), 'image': self.img.get(p['photo'], 'person'),
                    'initials': initials(p['name']), 'date': None, 'meta': t(p['role'] or p['institution']) or None, 'text': None}
        r = self.rec[kind].get(slug)
        if not r:
            return None
        text = r['excerpt'] or r['summary']
        if kind == 'activities':
            style, image = 'icon', {'small': {'src': local_asset(r['logo']), 'w': None, 'h': None}, 'large': {'src': local_asset(r['logo']), 'w': None, 'h': None}} if r['logo'] else None
            meta = next((x for x in r['tags'] if x in COMMUNITY_TYPES), None)
        elif kind == 'area':
            art = HOME['areaIllustrations'].get(slug)
            style, image = 'art', {'small': {'src': asset(art) if art else r['logo'], 'w': None, 'h': None}, 'large': {'src': asset(art) if art else r['logo'], 'w': None, 'h': None}}
            meta = None
        else:
            style, image = ('project' if kind == 'projects' else 'logo'), self.img.get(r['logo'], 'logo')
            meta = '–'.join(x for x in [year(r['start']), year(r['end'])] if x) if kind == 'projects' else (r['status'] or None)
        return {'kind': kind, 'style': style, 'href': self.href(kind, slug), 'title': t(r['name']), 'image': image, 'initials': plain(r['name'])[:1],
                'date': None, 'meta': t(meta) if meta else None, 'text': t(first_sentence(text, 140)) if text else None}

    def cards(self, kind, slugs):
        return [c for c in (self.card(kind, s) for s in slugs) if c]

    def tabs(self, kind, slug, display, skip=(), heading=None):
        """'Related' tabs: one tab per kind of linked record, empty tabs left out."""
        groups = self.g.shown(kind, slug, display)
        panels = []
        for k in TAB_ORDER:
            if k in skip or k not in groups:
                continue
            cs = self.cards(k, groups[k])
            if cs:
                panels.append({'id': k, 'label': LABELS[k], 'count': len(cs), 'cards': cs})
        return {'uid': f'tabs-{kind}-{slug}', 'heading': heading, 'panels': panels}

    def involved(self, kind, r):
        """Who is involved in a record, split into leads and everyone else – each person once."""
        pool = [p for p in self.people if (p['status'] != 'Alumni' if kind == 'collaborations' else is_current(p))]
        linked = set(self.g.links(kind, r['slug']).get('people', []))
        removed = set()

        def is_lead(p):
            return p['id'] not in removed and ((kind == 'activities' and r['slug'] in p['leads']))

        def is_in(p):
            return p['id'] in linked or r['slug'] in (p['related'].get(kind) or [])

        leads = sorted([p for p in pool if is_lead(p)], key=lambda p: surname_key(p['name']))
        others = sorted([p for p in pool if not is_lead(p) and is_in(p)], key=lambda p: surname_key(p['name']))
        return leads, others

    def people_of(self, org_kind, slug):
        return [p for p in self.current if p['institutionKind'] == org_kind and p['institutionSlug'] == slug]

    # ------------------------------------------------------------------ site-wide pieces
    def stats(self):
        members = self.d['members']
        years = sorted({e['start'].year for e in self.events if e['start'].year >= 2024})
        acts = self.d['activities']
        return {
            'members': len(members),
            'services': sum(1 for s in self.d['services'] if s['status'] == 'Selected'),
            'communities': len(acts),
            'leading': sum(1 for a in acts if 'Leading' in a['tags']),
            'projects': len(self.d['projects']),
            'people': len(self.people),
            'events_total': sum(1 for e in self.events if e['start'].year >= 2024),
            'events_since': years[0] if years else TODAY.year,
        }

    def ukmap(self):
        """Member map: one dot per city. Projection fitted to the outline (see tools/geo)."""
        A, B, C, D = 62.68, 520.7, -3656.72, 4739.31
        merc = lambda lat: math.log(math.tan(math.pi / 4 + lat * math.pi / 360))
        cities = {}
        for m in self.d['members']:
            loc = loc_of(m)
            if not loc:
                REPORT.warn(f"members/{m['slug']}", 'no City, Latitude and Longitude in Baserow, so it is missing from the member maps')
                continue
            c = cities.setdefault(loc['city'], {'city': loc['city'], 'x': round(A * loc['lon'] + B, 2), 'y': round(C * merc(loc['lat']) + D, 2), 'members': []})
            c['members'].append({'slug': m['slug'], 'name': t(m['name']), 'href': f"/members/{m['slug']}/", 'abs': f"{BASEURL}/members/{m['slug']}/"})
        out = []
        size = lambda c: 11 + min(len(c['members']), 6) * 2.2 if len(c['members']) > 1 else 10
        for i, c in enumerate(sorted(cities.values(), key=lambda c: c['y'])):
            n = len(c['members'])
            r = size(c)
            # Hover area: a little past the dot, but never into the gap's far half, so neighbours never overlap.
            gaps = [math.dist((c['x'], c['y']), (o['x'], o['y'])) - r - size(o) for o in cities.values() if o is not c]
            hit = max(r, min(r + 6, r + min(gaps, default=12) / 2))
            names = ', '.join(plain(m['name']) for m in c['members'])
            out.append({**c, 'i': i, 'n': n, 'r': round(r, 1), 'hit': round(hit, 1), 'halo': round(r + 16, 1), 'ty': round(c['y'] + 6, 2),
                        'single_href': c['members'][0]['href'] if n == 1 else None,
                        'label': t(f"{plain(c['members'][0]['name'])}, {c['city']}" if n == 1 else f"{c['city']}: {n} members – {names}")})
        data = [{'city': c['city'], 'x': c['x'], 'y': c['y'], 'members': [{'name': plain(m['name']), 'slug': m['slug'], 'href': m['abs']} for m in c['members']]} for c in out]
        return {'cities': out, 'city_of': {m['slug']: loc_of(m)['city'] for m in self.d['members'] if loc_of(m)}, 'popup_data': data,
                'outline': (DATA.parent / 'tools/geo/uk-outline.txt').read_text().strip()}

    def orbit(self):
        """Hero art: Platforms, then Clubs and UK-led Communities, then the rest, orbiting the logo mark."""
        acts = [a for a in self.d['activities'] if a['logo'] and a['logo'].lower().endswith('.svg') and a['slug'] != 'fellowship']
        platforms = [a for a in acts if 'Platform' in a['tags']]
        led = [a for a in acts if a not in platforms and ('Club' in a['tags'] or 'Leading' in a['tags'])]
        others = [a for a in acts if a not in platforms and a not in led]
        spec = [(26, 9.5, 120, platforms, 'ELIXIR Platforms'), (39, 8.5, 170, led, 'ELIXIR-UK Clubs and UK-led Communities'),
                (51, 7.5, 230, others, 'ELIXIR Communities and Focus Groups')]
        rings = []
        for k, (r, size, dur, items, label) in enumerate(spec):
            nodes = []
            for j in range(6):
                a = j / 6 * math.pi * 2 + k * 0.5 + 0.26
                nodes.append({'cx': round(50 + r * math.cos(a), 3), 'cy': round(50 + r * math.sin(a), 3), 'r': 0.7 if k == 0 else 0.5})
            rings.append({'k': k, 'r': r, 'size': size, 'dur': dur, 'dir': 'reverse' if k % 2 else 'normal', 'label': label, 'nodes': nodes,
                          'items': [{'href': f"/activities/{a['slug']}/", 'name': t(a['name']), 'icon': local_asset(a['logo']),
                                     'deg': round(i / len(items) * 360 + k * 17, 3)} for i, a in enumerate(items)]})
        return {'rings': rings, 'mark': (DATA.parent / 'tools/geo/logo-mark.txt').read_text().strip()}

    def header(self):
        clubs = [a for a in self.d['activities'] if 'Club' in a['tags']]
        items = []
        for i, item in enumerate(NAV):
            mega = item.get('mega')
            mega = mega if mega and (mega.get('intro') or mega.get('columns')) else None     # no panel: a plain link
            columns, cta = (mega or {}).get('columns') or [], (mega or {}).get('cta') or {}
            hrefs = [item['href']] + ([l['href'] for c in columns for l in c.get('links') or []])
            items.append({**item, 'i': i, 'cta': bool(item.get('cta')), 'mega': mega and {
                'intro': mega.get('intro') or '', 'art': mega.get('art') or None, 'cta': cta if cta.get('href') else item, 'feature': mega.get('feature') or None, 'has_columns': len(columns) > 0,
                'columns': [{'heading': c['heading'], 'links': [{'label': l['label'], 'href': l['href'], 'desc': l.get('desc') or None} for l in c.get('links') or []]} for c in columns],
            }, 'section_hrefs': [h for h in hrefs if h != '/']})
        return {
            'items': items,
            'next_events': [{'href': self.href('events', e['slug']), 'day': date_span(e['start'], e['end'])['day'], 'month': date_span(e['start'], e['end'])['month'], 'type': t(e['type']),
                             'format': {'in-person': 'In person', 'hybrid': 'Hybrid'}.get(e['format'], 'Online'), 'title': t(e['title'])} for e in self.upcoming[:3]],
            'latest': [{'href': self.href('news', n['slug']), 'image': self.img.get(n['image'], 'photo'), 'category': t(n['category']),
                        'date': date_parts(n['date'])['long'], 'title': t(n['title'])} for n in self.news_sorted[:3]],
            'clubs': [{'href': f"/activities/{c['slug']}/", 'name': t(c['name']), 'icon': self.icon(c)} for c in clubs],
            'members': len(self.d['members']),
        }

    # ------------------------------------------------------------------ pages
    def home(self, stats):
        yt = re.search(r'(?:youtu\.be/|v=|embed/)([A-Za-z0-9_-]{11})', HOME.get('storyVideo') or '')
        names = {'services': 'services', 'projects': 'projects', 'activities': 'communities', 'events': 'events'}
        areas = []
        for slug in HOME['thematic']:
            r = self.rec['area'][slug]
            links = self.g.links('area', slug)
            counts = [{'n': len(links[k]), 'label': names[k]} for k in ['services', 'projects', 'activities', 'events'] if links.get(k)][:3]
            areas.append({'href': f'/area/{slug}/', 'name': t(r['name']), 'art': asset(HOME['areaIllustrations'].get(slug)), 'counts': counts})
        leads = [a for a in self.d['activities'] if 'Leading' in a['tags'] or 'Club' in a['tags']]
        services = [s for s in self.d['services'] if s['status'] == 'Selected']
        news = []
        for n in self.news_sorted[:3]:
            news.append({'href': self.href('news', n['slug']), 'image': self.img.get(n['image'], 'photo'), 'meta': f"{t(n['category'])} · {date_parts(n['date'])['long']}",
                         'title': t(n['title']), 'sum': t(first_sentence(n['excerpt'], 180))})
        amp = HOME.get('amplifier') or {}
        if amp.get('clubChecked') and int(amp['clubChecked']) < TODAY.year - 1:
            REPORT.warn('home', f"the Club reach figure ({amp.get('clubPeople')}) was last checked in {amp['clubChecked']}: update it in Main pages → Home")
        return {
            'intro': t(HOME['intro']), 'video': yt.group(1) if yt else None, 'stats': stats,
            'ways': [{'who': w['who'], 'title': w['title'], 'text': t(w['text']), 'label': w['label'], 'href': w['href'], 'art': asset(w['illustration'])} for w in HOME.get('ways') or []],
            'amplifier': {'title': t(amp.get('title') or ''), 'text': t(amp.get('text') or ''), 'club_people': amp.get('clubPeople') or None, 'club_label': amp.get('clubLabel') or ''},
            'nations': len({NATION_OF_CITY.get(loc['city'], 'England') for loc in (loc_of(m) for m in self.d['members']) if loc}),
            'mission': [{'title': m['title'], 'text': m['text'], 'href': m['href'], 'art': asset(m['illustration']), 'highlight': bool(m.get('highlight')), 'draft': bool(m.get('draft'))} for m in HOME['mission']],
            'areas': areas,
            'leads': [{'href': f"/activities/{a['slug']}/", 'name': t(a['name']), 'icon': self.icon(a), 'kind': 'ELIXIR-UK Club' if 'Club' in a['tags'] else 'ELIXIR Community'} for a in leads],
            'leads_abroad': sum(1 for a in leads if 'Club' not in a['tags']),
            'news': news,
            'upcoming': [{'href': self.href('events', e['slug']), 'day': date_span(e['start'], e['end'])['day'], 'month': date_span(e['start'], e['end'])['month'], 'type': t(e['type']) + (' · Online' if e['format'] == 'online' else ''), 'title': t(e['title'])} for e in self.upcoming[:4]],
            'services_count': len(services),
            'services': [{'href': self.href('services', s['slug']), 'name': t(s['name']), 'logo': self.img.get(s['logo'], 'logo')} for s in services if s['logo']][:15],
            'jsonld': {'@context': 'https://schema.org', '@type': 'Organization', 'name': 'ELIXIR-UK', 'url': 'https://elixiruknode.org',
                       'parentOrganization': {'@type': 'Organization', 'name': 'ELIXIR', 'url': 'https://elixir-europe.org'},
                       'member': [{'@type': 'Organization', 'name': plain(m['name'])} for m in self.d['members']]},
        }

    def about(self, stats):
        order = ['Heads of Node', 'Coordination office', 'Management Committee', 'Scientific Development Group', 'Scientific and Industry Advisory Board']
        gov = []
        for g in order:
            ps = sorted([p for p in self.current if g in p['governance']], key=lambda p: surname_key(p['name']))
            if ps:
                gov.append({'name': g, 'people': [self.person(p) for p in ps]})
        # Distributed ELIXIR diagram: Nodes placed loosely on a jittered grid, each linked to its three
        # nearest neighbours; the Hub coordinates; ELIXIR-UK highlighted with its member organisations.
        seed = [11]

        def rnd():
            seed[0] = seed[0] * 16807 % 2147483647
            return seed[0] / 2147483647
        nodes = []
        for gy in range(5):
            for gx in range(5):
                if (gx == 2 and gy == 2) or rnd() < 0.12:
                    continue
                nodes.append({'x': 40 + gx * 55 + (rnd() - 0.5) * 30, 'y': 40 + gy * 55 + (rnd() - 0.5) * 30, 'uk': False})
        uk = min(nodes, key=lambda n: math.hypot(n['x'] - 70, n['y'] - 85))
        uk['uk'] = True
        mesh = set()
        for i, n in enumerate(nodes):
            near = sorted([(math.hypot(n['x'] - m['x'], n['y'] - m['y']), j) for j, m in enumerate(nodes) if j != i])[:3]
            for _, j in near:
                mesh.add((min(i, j), max(i, j)))
        r2 = lambda v: round(v, 2)
        members = [{'x': r2(uk['x'] + (26 + (i % 2) * 6) * math.cos(i / 10 * math.pi * 2)), 'y': r2(uk['y'] + (26 + (i % 2) * 6) * math.sin(i / 10 * math.pi * 2))} for i in range(10)]
        steering = sorted([p for p in self.current if 'Steering Committee' in p['governance']], key=lambda p: (plain(p['institution'] or '').lower(), surname_key(p['name'])))
        groups = {g['name']: g['people'] for g in gov}
        return {
            'stats': stats, 'gov': gov,
            # Organigram: each body's people, the Steering Committee being one representative per member organisation
            'org': {'steering': [self.person(p) for p in steering], 'heads': groups.get('Heads of Node', []),
                    'office': groups.get('Coordination office', []), 'management': groups.get('Management Committee', []),
                    'sdg': groups.get('Scientific Development Group', []), 'siab': groups.get('Scientific and Industry Advisory Board', [])},
            'diagram': {
                'hub': {'x': 150, 'y': 150},
                'nodes': [{'x': r2(n['x']), 'y': r2(n['y']), 'r': 11 if n['uk'] else 7, 'uk': n['uk']} for n in nodes],
                'mesh': [{'x1': r2(nodes[i]['x']), 'y1': r2(nodes[i]['y']), 'x2': r2(nodes[j]['x']), 'y2': r2(nodes[j]['y'])} for i, j in sorted(mesh)],
                'uk': {'x': r2(uk['x']), 'y': r2(uk['y']), 'label_y': r2(uk['y'] - 42)},
                'uk_members': members,
            },
        }

    def activities_index(self):
        acts = sorted([r for r in self.d['activities'] if r['slug'] != 'fellowship'], key=lambda r: plain(r['name']).lower())
        clubs = [r for r in acts if 'Club' in r['tags']]
        europe = [r for r in acts if r not in clubs]
        type_of = lambda r: next((x for x in r['tags'] if x in ('Platform', 'Community', 'Focus Group')), 'Community')
        text = lambda r: t(r['excerpt'] or first_sentence(r['summary'], 160))
        types = [('Platform', 'Platforms', 'overarching areas, such as data, tools or training, that span the work of many Communities.'),
                 ('Community', 'Communities', 'established groups focused on a specific life science domain.'),
                 ('Focus Group', 'Focus Groups', 'newer groups working on a specific topic for a set period, after which they either become a Community or close.')]
        return {
            'count': len(acts),
            'clubs': [{'href': f"/activities/{r['slug']}/", 'name': t(r['name']), 'icon': self.icon(r), 'text': text(r)} for r in clubs],
            'europe': [{'href': f"/activities/{r['slug']}/", 'name': t(r['name']), 'icon': self.icon(r), 'type': type_of(r), 'leading': 'Leading' in r['tags'], 'text': text(r)} for r in europe],
            'types': [{'key': k, 'label': l, 'text': x, 'n': sum(1 for r in europe if type_of(r) == k)} for k, l, x in types],
            'past': [{'href': f"/activities/{r['slug']}/", 'name': t(r['name']), 'icon': self.icon(r), 'leading': 'Leading' in r['tags']} for r in self.past_acts],
        }

    def join_in(self, opps):
        # The live parts of /join-in/: each Club with its join link, open calls, the next events
        clubs = sorted([r for r in self.d['activities'] if 'Club' in r['tags']], key=lambda r: plain(r['name']).lower())
        leading = sorted([r for r in self.d['activities'] if 'Leading' in r['tags'] and 'Club' not in r['tags']], key=lambda r: plain(r['name']).lower())
        up = sorted([e for e in self.events if is_upcoming(e) and e['status'] != 'cancelled'], key=lambda e: e['start'])
        return {
            'clubs': [{'href': f"/activities/{r['slug']}/", 'name': t(r['name']), 'icon': self.icon(r), 'join': r['joinLink'] or None,
                       'text': t(r['excerpt'] or first_sentence(r['summary'], 140)) or None} for r in clubs],
            'leading': [{'href': f"/activities/{r['slug']}/", 'name': t(r['name']), 'icon': self.icon(r)} for r in leading],
            'open_calls': sum(1 for o in opps if o['open']),
            'next_events': [{'href': self.href('events', e['slug']), 'title': t(e['title']), 'date': date_span(e['start'], e['end'])['short']} for e in up[:3]],
            'members': len(self.d['members']),
            'description': None, 'jsonld': None,
        }

    def activity(self, r):
        links = self.g.links('activities', r['slug'])
        events = [self.events_by[s] for s in links.get('events', []) if s in self.events_by]
        upcoming = sorted([e for e in events if is_upcoming(e)], key=lambda e: e['start'])
        past = sorted([e for e in events if not is_upcoming(e)], key=lambda e: e['start'], reverse=True)
        leads, others = self.involved('activities', r)
        fellowship = r['slug'] == 'fellowship'
        kind = 'Fellowship' if fellowship else next((x for x in r['tags'] if x in COMMUNITY_TYPES), 'Community')
        club = kind == 'Club'
        closed = r['status'] == 'Past'
        nxt = upcoming[0] if upcoming and not closed else None
        call = nxt and nxt['type'] == 'Community Call'
        lead_ids = {p['id'] for p in leads}
        ev = lambda e: {'href': self.href('events', e['slug']), 'date': date_span(e['start'], e['end'])['short'], 'title': t(e['title']),
                        'meta': fmt_where(e) + (f" · {event_time(e['start'], e['startTime'], '', e.get('timezone'))}" if e['startTime'] else ''), 'recording': bool(e['recording'])}
        return {
            'network': f"/network/#activities/{r['slug']}",
            'name': t(r['name']), 'stop': needs_stop(r['name']), 'club': club, 'fellowship': fellowship,
            'kind_label': {'Club': 'ELIXIR-UK Club', 'Community': 'ELIXIR Europe', 'Focus Group': 'ELIXIR Europe', 'Platform': 'ELIXIR Europe', 'Fellowship': 'ELIXIR-UK Fellowship'}[kind],
            'leading': 'Leading' in r['tags'],
            'closed': f"This {kind.lower()} has closed. Its page stays as a record of the UK’s part in it." if closed else None,
            'lead_text': t(r['excerpt'] or first_sentence(r['summary'], 260)) or None,
            'join': None if closed else (r['joinLink'] or None),
            # The group's own leads or coordinators list (Activities "Email"); never a person's address
            'contact': None if closed else (r.get('contact') or None),
            'website': r['website'] if r['website'] and 'elixiruknode.org' not in r['website'] else None,
            'icon': self.icon(r),
            'next': nxt and {'href': self.href('events', nxt['slug']), 'label': 'Next call' if call else 'Next event',
                             'when': date_span(nxt['start'], nxt['end'])['long'] + (f", {event_time(nxt['start'], nxt['startTime'], '', nxt.get('timezone'))}" if nxt['startTime'] else ''),
                             'title': t(nxt['title']), 'go': 'Join in' if call else 'Register'},
            'fellows': [{**self.person(p), 'badge': 'Lead' if p['id'] in lead_ids else None} for p in leads + [o for o in others if o['id'] not in lead_ids]] if fellowship else [],
            'body': r['body'] or f"<p>{t(r['summary'])}</p>",
            'leads': [self.person(p) for p in leads],
            'others': [self.person(p) for p in others],
            # Related records of every kind except organisations and people (they come through the leads) and
            # events (they have their own section above)
            'tabs': self.tabs('activities', r['slug'], r['display'], skip=('events', 'people', 'members', 'collaborations'), heading='Related'),
            'events_heading': 'Community calls' if club else 'Events',
            'has_events': len(events) > 0,
            'upcoming': [ev(e) for e in upcoming], 'past': [ev(e) for e in past],
            'none_text': 'Nothing scheduled yet' + (' – join to hear about the next one.' if r['joinLink'] else '.'),
            'join_text': 'Joining is free. You’ll get invitations to every Community Call and news from the Club.' if club else 'Find out how to take part.',
            'join_label': 'Join the Club' if club else 'Join in',
        }

    def member(self, r):
        links = self.g.links('members', r['slug'])
        here = self.people_of('members', r['slug'])
        linked = set(links.get('people', []))
        people = [p for p in self.current if p in here or p['id'] in linked]
        reps = [p for p in people if 'Steering Committee' in p['governance']]
        crew = [p for p in people if p not in reps]
        # Stories and events: about the organisation itself, plus those its people are part of
        news_ids, event_ids = set(links.get('news', [])), set(links.get('events', []))
        acts = {}
        for p in here:
            pl = self.g.links('people', p['id'])
            news_ids |= set(pl.get('news', []))
            event_ids |= set(pl.get('events', []))
            mine = set(p['related'].get('activities') or []) | set(p['leads']) | set(pl.get('activities', []))
            for s in mine:
                acts[s] = acts.get(s, 0) + 1
        stories = sorted([self.news_by[s] for s in news_ids if s in self.news_by], key=lambda n: n['date'], reverse=True)
        evs = sorted([self.events_by[s] for s in event_ids if s in self.events_by], key=lambda e: e['start'], reverse=True)
        act_cards = self.cards('activities', list(acts))
        for c in act_cards:
            n = acts[c['href'].split('/')[2]]
            c['meta'] = t(f"{n} {'person' if n == 1 else 'people'} from {plain(r['name'])}")
        act_cards.sort(key=lambda c: (-acts[c['href'].split('/')[2]], c['title']))
        city = (loc_of(r) or {}).get('city')
        crew_view = lambda p: {**self.person(p)}
        return {
            'network': f"/network/#members/{r['slug']}",
            'name': t(r['name']), 'stop': needs_stop(r['name']), 'slug': r['slug'],
            'logo': self.img.get(r['logo'], 'logo'), 'initials': initials(r['name']),
            'city': city, 'since': year(r['start']) or None, 'summary': t(r['summary']) or None, 'website': r['website'] or None,
            'reps': [self.person(p) for p in reps],
            'reps_plural': len(reps) > 1,
            'crew': [crew_view(p) for p in crew[:10]], 'crew_count': len(crew),
            'services': self.cards('services', links.get('services', [])),
            'communities': act_cards,
            'projects': [{'href': self.href('projects', s), 'name': t(self.rec['projects'][s]['name']), 'meta': t(next((x for x in self.rec['projects'][s]['tags'] if x not in HIDDEN_PROJECT_TAGS), None)) or None} for s in links.get('projects', [])],
            'events': self.cards('events', [e['slug'] for e in evs]),
            'news': self.cards('news', [n['slug'] for n in stories]),
            'jsonld': {'@context': 'https://schema.org', '@type': 'Organization', 'name': plain(r['name']), 'url': r['website'] or None, 'logo': r['logo'] or None,
                       'memberOf': {'@type': 'Organization', 'name': 'ELIXIR-UK'}},
        }

    def record(self, kind, r):
        """Single service, project, collaborator or thematic area."""
        links = self.g.links(kind, r['slug'])
        hosts = [self.rec['members'][s] for s in links.get('members', []) if s in self.rec['members']]
        leads, others = self.involved(kind, r)
        status = next((s for s in LABELS_SVC['statuses'] if s['tag'] == r['status']), None)
        recognitions = [x for x in LABELS_SVC['recognitions'] if x['tag'] in r['tags']]
        facts = []
        if kind == 'services' and status:
            facts.append({'k': 'Status', 'v': status['title'].replace(' services', '')})
        if kind == 'services' and r['start']:
            facts.append({'k': 'Endorsed since', 'v': year(r['start'])})
        if kind == 'projects' and r['start']:
            facts.append({'k': 'Dates', 'v': year(r['start']) + (f"–{year(r['end'])}" if r['end'] and year(r['end']) != year(r['start']) else '')})
        if kind == 'projects' and [x for x in r['tags'] if x not in HIDDEN_PROJECT_TAGS]:
            facts.append({'k': 'Type', 'v': ' · '.join(x for x in r['tags'] if x not in HIDDEN_PROJECT_TAGS)})
        if kind == 'projects' and r.get('funder'):
            facts.append({'k': 'Funded by', 'v': r['funder']})
        if kind == 'projects' and r.get('programme'):
            facts.append({'k': 'Programme', 'v': r['programme']})
        if kind == 'projects' and r.get('budget'):
            sym = {'EUR': '€', 'GBP': '£'}.get(r.get('currency'), '')
            facts.append({'k': 'Total budget', 'v': f"{sym}{round(r['budget']):,}"})
            if r.get('share'):
                facts.append({'k': 'To ELIXIR-UK members', 'v': f"{sym}{round(r['share']):,}"})
        if 'Leading' in r['tags']:
            facts.append({'k': 'Role', 'v': 'Led or coordinated by ELIXIR-UK'})
        def funder_page(u):
            # The funder's own record of the project, named after where it lives
            if not u:
                return None
            label = 'View on CORDIS' if 'cordis.europa.eu' in u else 'View on Gateway to Research' if 'gtr.ukri.org' in u else 'View funder page'
            return {'href': u, 'label': label}
        art = HOME['areaIllustrations'].get(r['slug']) if kind == 'area' else None
        schema = {'services': 'SoftwareApplication', 'collaborations': 'Organization', 'projects': 'ResearchProject', 'area': 'Thing'}[kind]
        lead = t(r['excerpt'] or (first_sentence(r['summary'], 240) if not r['body'] else '')) or None
        if not r['body'] and lead == t(r['summary']):
            lead = None     # with no longer text, the excerpt is already the About section: don't print it twice
        return {
            'network': None if kind in ('area', 'collaborations') else f"/network/#{kind}/{r['slug']}",
            'kind': kind, 'singular': SINGULAR[kind], 'plural': PLURAL[kind],
            'name': t(r['name']), 'stop': needs_stop(r['name']),
            'status': status['title'].replace(' services', '') if status else None,
            'lead_text': lead,
            'recognitions': [{'slug': slugify(x['tag']), 'short': x['short'], 'text': x['text']} for x in recognitions],
            'website': r['website'] or None, 'join': r['joinLink'] or None,
            'funder_page': funder_page(r.get('funder_page')),
            'art': asset(art), 'logo': self.img.get(r['logo'], 'logo'),
            'body': r['body'] or None, 'summary': t(r['summary']) or 'No description yet.',
            'facts': facts, 'is_service': kind == 'services',
            'hosts': [{'href': f"/members/{m['slug']}/", 'name': t(m['name']), 'logo': self.img.get(m['logo'], 'logo')} for m in hosts],
            'hosts_label': 'Run by' if kind == 'services' else 'Members involved',
            'leads': [self.person(p) for p in leads], 'others': [self.person(p) for p in others],
            'tabs': self.tabs(kind, r['slug'], r['display'], skip=('people',) + (('members',) if hosts else ()), heading='Related'),
            'jsonld': {'@context': 'https://schema.org', '@type': schema, 'name': plain(r['name']), 'url': r['website'] or None, 'logo': r['logo'] or None,
                       'description': plain(r['excerpt'] or r['summary']) or None},
        }

    def members_timeline(self, recs):
        """Members page: every member by the year it joined, from "Year membership started". One column per year up to now,
        the running total for the step line, and the logos of that year's new members."""
        dated = [r for r in recs if r['start']]
        for r in recs:
            if not r['start']:
                REPORT.warn(f"members/{r['slug']}", 'no "Year membership started" in Baserow, so it is missing from the membership timeline')
        if not dated:
            return None
        first, last = min(r['start'].year for r in dated), max(TODAY.year, max(r['start'].year for r in dated))
        total, years = 0, []
        for y in range(first, last + 1):
            joined = sorted((r for r in dated if r['start'].year == y), key=lambda r: plain(r['name']).lower())
            total += len(joined)
            years.append({'year': y, 'added': len(joined), 'total': total,
                          'joined': [{'href': self.href('members', r['slug']), 'name': plain(r['name']), 'logo': self.img.get(r['logo'], 'logo'),
                                      'letter': plain(r['name'])[:1]} for r in joined]})
        for c in years:
            c['height'] = round(c['total'] / total * 0.82, 3)     # share of the chart's height; the top stays clear for the number
            c['wide'] = c['added'] > 6                            # a year with many members (the founding year) gets a wider column
        return {'first': first, 'first_total': years[0]['total'], 'total': total, 'years': years}

    def directory_list(self, kind):
        recs = sorted(self.d[kind], key=lambda r: plain(r['name']).lower())
        href = lambda r: self.href(kind, r['slug'])
        sum_ = lambda r, n: t(r['excerpt'] or first_sentence(r['summary'], n)) or None
        out = {'count': len(recs), 'members': [], 'timeline': None, 'collaborations': [], 'areas': [], 'project_groups': []}
        if kind == 'members':
            out['members'] = [{'slug': r['slug'], 'href': href(r), 'name': t(r['name']), 'logo': self.img.get(r['logo'], 'logo'), 'letter': plain(r['name'])[:1],
                               'meta': ' · '.join(x for x in [(loc_of(r) or {}).get('city'), f"since {year(r['start'])}" if r['start'] else ''] if x)} for r in recs]
            out['timeline'] = self.members_timeline(recs)
        if kind == 'collaborations':
            out['collaborations'] = [{'href': href(r), 'name': t(r['name']), 'logo': self.img.get(r['logo'], 'logo'), 'letter': plain(r['name'])[:1],
                                      'sum': t(first_sentence(r['summary'], 110)) if r['summary'] else None} for r in recs]
        if kind == 'area':
            out['areas'] = [{'href': href(r), 'name': t(r['name']), 'art': asset(HOME['areaIllustrations'].get(r['slug'])) or (local_asset(r['logo']) if r['logo'] else None),
                             'sum': t(first_sentence(r['summary'], 140)) if r['summary'] else None} for r in recs]
        if kind == 'projects':
            by_start = lambda r: r['start'] or dt.date(1900, 1, 1)
            def item(r):
                # The member organisations funded through the project, as on the project's own page
                ms = [s for s in self.g.links('projects', r['slug']).get('members', []) if s in self.rec['members']]
                names = sorted(plain(self.rec['members'][s]['name']) for s in ms)
                return {'href': href(r), 'name': t(r['name']), 'sum': sum_(r, 160),
                        'years': year(r['start']) + (f"–{year(r['end'])}" if r['end'] and year(r['end']) != year(r['start']) else ''),
                        'members': ', '.join(names[:5]) + (f' and {len(names) - 5} more' if len(names) > 5 else ''),
                        # for the filters on the page
                        'member_slugs': ' '.join(ms), 'funders': '|'.join(r.get('funders') or []), 'programme': r.get('programme') or '',
                        'funding': ' · '.join(x for x in (r.get('funder') or '', r.get('programme') or '') if x),
                        'year_list': ' '.join(str(y) for y in range(r['start'].year, (r['end'] or r['start']).year + 1)) if r['start'] else '',
                        # exact dates for current/past and the timeline; no end date means it runs to the end of its start year
                        'start': r['start'].isoformat() if r['start'] else '',
                        'end': (r['end'] or dt.date(r['start'].year, 12, 31)).isoformat() if r['start'] else (r['end'].isoformat() if r['end'] else '')}
            # One list, newest first; projects with no dates go last
            if recs:
                out['project_groups'].append({'id': 'all', 'title': '', 'text': '', 'n': len(recs),
                                              'subs': [{'title': '', 'items': [item(r) for r in sorted(recs, key=by_start, reverse=True)]}]})
            # Filter menus: members with projects, funders and programmes
            items_ = [i for g in out['project_groups'] for s in g['subs'] for i in s['items']]
            counts = {}
            for i in items_:
                for s in i['member_slugs'].split():
                    counts[s] = counts.get(s, 0) + 1
            out['filter_members'] = [{'slug': s, 'name': t(self.rec['members'][s]['name']), 'n': n}
                                     for s, n in sorted(counts.items(), key=lambda x: plain(self.rec['members'][x[0]]['name']).lower())]
            out['filter_funders'] = sorted({f for i in items_ for f in i['funders'].split('|') if f}, key=str.lower)
            out['filter_programmes'] = sorted({i['programme'] for i in items_ if i['programme']}, key=str.lower)
            out['filter_years'] = sorted({int(y) for i in items_ for y in i['year_list'].split()}, reverse=True)
        return out

    def services_index(self):
        recs = self.d['services']
        groups = []
        for s in LABELS_SVC['statuses']:
            items = sorted([r for r in recs if r['status'] == s['tag']], key=lambda r: plain(r['name']).lower())
            if items:
                groups.append({'tag': s['tag'], 'id': s['tag'].lower(), 'title': s['title'], 'text': s['text'], 'draft': bool(s.get('draft')), 'items': [{
                    'href': self.href('services', r['slug']), 'name': t(r['name']), 'logo': self.img.get(r['logo'], 'logo'),
                    'sum': t(r['excerpt'] or first_sentence(r['summary'], 130)) or None,
                    'labels': ' '.join(slugify(x) for x in r['tags']),
                    'badges': [{'short': x['short'], 'text': x['text']} for x in LABELS_SVC['recognitions'] if x['tag'] in r['tags']]} for r in items]})
        return {
            'all': len(recs), 'selected': sum(1 for r in recs if r['status'] == 'Selected'), 'groups': groups,
            'recognitions': [{'slug': slugify(x['tag']), 'short': x['short'], 'text': x['text'], 'n': sum(1 for r in recs if x['tag'] in r['tags'])} for x in LABELS_SVC['recognitions']],
            'statuses': [{'title': s['title'], 'text': s['text'], 'draft': bool(s.get('draft'))} for s in LABELS_SVC['statuses']],
        }

    def cms_index(self):
        """What the editor's pickers offer, published on the site as /cms-index.json.
        People: everyone with a published profile, by number. The numbers are real numbers, not text, as in the stories:
        otherwise the picker can't match people who are already tagged, and shows an empty box.
        Records: every service, member, project … by slug. Nothing here is stored in the repository."""
        ps = sorted((p for p in self.people if p.get('rowId')), key=lambda p: surname_key(p['name']))
        out = {'people': [{'value': p['rowId'], 'label': ' – '.join(x for x in [plain(p['name']), plain(p['institution'] or p['role']), 'alumni' if p['status'] == 'Alumni' else ''] if x)} for p in ps]}
        for k in KINDS:
            # Past focus groups stay on the list, marked, so stories tagged with them keep the tag when edited
            out[k] = sorted([{'value': r['slug'], 'label': plain(r['name']) + (' (past)' if r['status'] == 'Past' else '')} for r in self.rec[k].values()], key=lambda o: o['label'].lower())
        out['events'] = [{'value': e['slug'], 'label': f"{plain(e['title'])} ({e['start']:%b %Y})"} for e in sorted(self.events, key=lambda e: e['start'], reverse=True)]
        out['news'] = [{'value': n['slug'], 'label': f"{plain(n['title'])} ({n['date'].year})"} for n in self.news_sorted]
        return out

    def people_index(self):
        order = ['Heads of Node', 'Coordination office', 'Management Committee', 'Steering Committee', 'Scientific Development Group', 'Scientific and Industry Advisory Board']
        # Everyone except alumni: collaborators are listed too, and can be picked out with the filter
        ps = sorted([p for p in self.people if p['status'] != 'Alumni'], key=lambda p: surname_key(p['name']))
        kind = {'members': 'member', 'collaborations': 'collaborator'}
        orgs = {'member': {}, 'collaborator': {}}
        for p in ps:
            if p['institutionSlug'] and p['institutionKind'] in kind:
                orgs[kind[p['institutionKind']]][p['institutionSlug']] = t(p['institution'])
        by_name = lambda d: [{'slug': k, 'name': n} for k, n in sorted(d.items(), key=lambda kv: plain(kv[1]).lower())]
        return {
            'groups': [{'name': g, 'slug': slugify(g)} for g in order if any(g in p['governance'] for p in ps)],
            'orgs_member': by_name(orgs['member']), 'orgs_collaborator': by_name(orgs['collaborator']),
            'people': [{**self.person(p), 'q': t(f"{p['name']} {p['role']} {p['institution']}".lower()), 'g': ' '.join(slugify(x) for x in p['governance']),
                        'org': p['institutionSlug'] or '', 'kind': kind.get(p['institutionKind'], '')} for p in ps],
        }

    def person_page(self, p):
        kind = p['institutionKind'] or 'members'
        org = self.rec[kind].get(p['institutionSlug']) if p['institutionSlug'] else None
        links = []
        if p['orcid']:
            links.append({'label': 'ORCID', 'icon': 'iD', 'href': p['orcid'] if p['orcid'].startswith('http') else f"https://orcid.org/{p['orcid']}"})
        if p['linkedin']:
            links.append({'label': 'LinkedIn', 'icon': 'in', 'href': p['linkedin']})
        if p['website']:
            links.append({'label': 'Website', 'icon': '↗', 'href': p['website']})
        leads = [self.rec['activities'][s] for s in p['leads'] if s in self.rec['activities']]
        tabs = self.tabs('people', p['id'], {'hide': [], 'show': []}, skip=('members',))
        return {
            **self.person(p), 'photo': self.img.get(p['photo'], 'person'),
            'org': org and {'href': self.href(kind, org['slug']), 'name': t(org['name']), 'logo': self.img.get(org['logo'], 'logo')},
            'links': links,
            # Each governance group links to the People page filtered to that group
            'governance': [{'name': g, 'href': f'/people/?role={slugify(g)}'} for g in p['governance']],
            'leads': [{'href': f"/activities/{a['slug']}/", 'name': t(a['name']), 'icon': self.icon(a)} for a in leads],
            'bio': t(p['bio']) or None, 'tabs': tabs,
            'jsonld': {'@context': 'https://schema.org', '@type': 'Person', 'name': plain(p['name']), 'honorificPrefix': p['honorific'] or None,
                       'jobTitle': p['role'] or None, 'affiliation': {'@type': 'Organization', 'name': plain(p['institution'])} if p['institution'] else None,
                       'sameAs': [l['href'] for l in links], 'memberOf': {'@type': 'Organization', 'name': 'ELIXIR-UK'}},
        }

    def news_list(self, items, updates=None):
        items = sorted(items, key=lambda n: n['date'], reverse=True)
        first, rest = items[:3], items[3:]                  # the three newest lead the page; no story is flagged by hand
        cats = {}
        for n in rest:
            cats[n['category']] = cats.get(n['category'], 0) + 1
        row = lambda n: {'href': self.href('news', n['slug']), 'image': self.img.get(n['image'], 'photo'), 'category': t(n['category']), 'cat': slugify(n['category']),
                         'date': date_parts(n['date'])['long'], 'title': t(n['title']), 'sum': t(n['excerpt']),
                         # Photo card: no format label or date disc; the facts row under the text
                         'external': False, 'format': None, 'format_slug': None, 'disc': None,
                         'facts': story_facts(n)}
        return {
            'top': [row(n) for n in first],
            'cats': [{'name': c, 'slug': slugify(c), 'n': n} for c, n in sorted(cats.items(), key=lambda x: -x[1])] if len({n['category'] for n in items}) > 1 else [],
            'items': [row(n) for n in rest], 'count': len(rest), 'page': 12,
            # Quick updates from the community: short items, most linking to someone else's page
            'updates': self.update_cards(updates or []),
            'update_filters': self.updates_filters(self.update_cards(updates or []), updates or []),
        }

    def updates_filters(self, cards, updates):
        acts = sorted({a for u in updates for a in (u.get('activities') or [])}, key=lambda a: plain(self.rec['activities'][a]['name']).lower())
        mems = sorted({m for u in updates for m in (u.get('members') or [])}, key=lambda m: plain(self.rec['members'][m]['name']).lower())
        hosts = {}
        for c in cards:
            hosts[c['host']] = hosts.get(c['host'], 0) + 1
        return {'years': [{'slug': y, 'name': y} for y in sorted({c['year'] for c in cards}, reverse=True)],
                'acts': [{'slug': a, 'name': plain(self.rec['activities'][a]['name'])} for a in acts],
                'mems': [{'slug': m, 'name': plain(self.rec['members'][m]['name'])} for m in mems],
                'hosts': [{'slug': h, 'name': h} for h, n in sorted(hosts.items(), key=lambda x: (-x[1], x[0]))]}

    def update_cards(self, updates):
        # Each update gets its own address on /news/updates/ (#its-title), so search results and links land on it
        seen, out = set(), []
        for u in updates:
            slug = base = slugify(u['title'])[:60].strip('-') or f"update-{u['id']}"
            n = 2
            while slug in seen:
                slug, n = f'{base}-{n}', n + 1
            seen.add(slug)
            host = urllib.parse.urlparse(u['link']).netloc.removeprefix('www.') if u['link'].startswith('http') else 'elixiruknode.org'
            out.append({'slug': slug, 'title': t(u['title']), 'date': date_parts(u['date'])['long'], 'iso': u['date'].isoformat(),
                        'year': str(u['date'].year), 'acts': ' '.join(u.get('activities') or []), 'mems': ' '.join(u.get('members') or []), 'host': host,
                        'text': t(u['text']) or None, 'short': t(first_sentence(u['text'], 200)) or None,
                        'href': u['link'] or None, 'external': u['link'].startswith(('http://', 'https://'))})
        return out

    def story(self, n):
        links = self.g.shown('news', n['slug'], n['display'])
        words = len(all_text(n).split())
        page_url = f"https://elixiruknode.org{self.href('news', n['slug'])}"
        q = urllib.parse.quote
        acts = set(links.get('activities', []))
        more = [x for x in self.news_sorted if x['slug'] != n['slug'] and acts & set(x['related'].get('activities') or [])][:3]
        more += [x for x in self.news_sorted if x['slug'] != n['slug'] and x not in more][:3 - len(more)]   # topped up with the newest
        return {
            'blocks': n['blocks'], 'category': t(n['category']), 'date': date_parts(n['date']), 'minutes': max(1, round(words / 220)), 'stop': needs_stop(n['title']), 'standfirst': t(n['standfirst'] or n['excerpt']),
            'image': self.img.get(n['image'], 'photo'),
            'share': {'linkedin': f'https://www.linkedin.com/sharing/share-offsite/?url={q(page_url, safe="")}',
                      'bluesky': f'https://bsky.app/intent/compose?text={q(plain(n["title"]) + " " + page_url, safe="")}',
                      'email': f'mailto:?subject={q(plain(n["title"]), safe="")}&body={q(page_url, safe="")}'},
            'people': [self.person(self.people_by[s]) for s in links.get('people', []) if s in self.people_by],
            'communities': [{'href': f'/activities/{s}/', 'name': t(self.rec['activities'][s]['name']), 'icon': self.icon(self.rec['activities'][s])} for s in links.get('activities', [])],
            'members': [{'href': f'/members/{s}/', 'name': t(self.rec['members'][s]['name'])} for s in links.get('members', [])],
            'tabs': self.tabs('news', n['slug'], n['display'], skip=('people', 'members', 'news'), heading='Related'),
            'more': self.cards('news', [x['slug'] for x in more]),
            'description': plain(n['excerpt']), 'share_image': self.img.share(n['image']),
            'jsonld': {'@context': 'https://schema.org', '@type': 'NewsArticle', 'headline': plain(n['title']), 'datePublished': n['date'].isoformat(),
                       'image': n['image'], 'description': plain(n['excerpt']), 'publisher': {'@type': 'Organization', 'name': 'ELIXIR-UK'}},
        }

    def event_list(self, items, external=None):
        up = sorted([e for e in items if is_upcoming(e)], key=lambda e: e['start'])
        past = sorted([e for e in items if not is_upcoming(e)], key=lambda e: e['start'], reverse=True)
        types, acts, mems = {}, {}, {}
        years = []
        # Other organisations' past events go in the archive too, hidden until the reader asks for them
        ext_past = sorted([x for x in (external or []) if (x['end'] or x['start']) < TODAY], key=lambda x: x['start'], reverse=True)
        mixed = sorted([('ours', e) for e in past] + [('ext', x) for x in ext_past], key=lambda p: p[1]['start'], reverse=True)
        for kind, e in mixed:
            if kind == 'ext':
                if not years or years[-1]['year'] != e['start'].year:
                    years.append({'year': e['start'].year, 'items': []})
                years[-1]['items'].append({'href': e['url'] or None, 'external': True, 'day': date_span(e['start'], e['end'])['day'], 'month': date_span(e['start'], e['end'])['month'],
                                           'title': t(e['title']), 'type': t(e['role']), 'type_slug': 'external',
                                           'where': t(e['where']), 'recording': False, 'slides': False, 'acts': '', 'mems': '', 'extras': ''})
                continue
            types[e['type']] = types.get(e['type'], 0) + 1
            links = self.g.links('events', e['slug'])
            a = [x for x in links.get('activities', []) if x in self.rec['activities']]
            m = [x for x in links.get('members', []) if x in self.rec['members']]
            for x in a:
                acts[x] = acts.get(x, 0) + 1
            for x in m:
                mems[x] = mems.get(x, 0) + 1
            if not years or years[-1]['year'] != e['start'].year:
                years.append({'year': e['start'].year, 'items': []})
            # Past events stay compact: date circle, type, title, where and what was recorded. Upcoming ones get photo cards.
            years[-1]['items'].append({'href': self.href('events', e['slug']), 'day': date_span(e['start'], e['end'])['day'], 'month': date_span(e['start'], e['end'])['month'], 'title': t(e['title']),
                                       'type': t(e['type']), 'type_slug': slugify(e['type']), 'where': fmt_where(e), 'recording': bool(e['recording']), 'slides': bool(e['slides']),
                                       # for the filters on the page
                                       'acts': ' '.join(a), 'mems': ' '.join(m), 'extras': ' '.join(x for x, on in (('recording', e['recording']), ('slides', e['slides'])) if on), 'external': False})
        name = lambda kind, slug: plain(self.rec[kind][slug]['name'])
        return {
            'upcoming': self.upcoming_with_external(up, external or []),
            'has_external': any(is_upcoming(x) for x in (external or [])),
            'past_count': len(past), 'types': [{'name': k, 'slug': slugify(k), 'n': v} for k, v in sorted(types.items(), key=lambda x: -x[1])],
            'years': years,
            'filter_years': [{'slug': str(y['year']), 'name': str(y['year'])} for y in years],
            'has_external_past': bool(ext_past),
            'filter_acts': [{'slug': x, 'name': name('activities', x)} for x in sorted(acts, key=lambda x: name('activities', x).lower())],
            'filter_mems': [{'slug': x, 'name': name('members', x)} for x in sorted(mems, key=lambda x: name('members', x).lower())],
        }

    def event_card(self, e):
        """An event as a photo card: date disc, online / hybrid / in person on the photo, then a row of facts.
        One day shows its time; several days show the dates only."""
        span = date_span(e['start'], e['end'])
        if e['end'] and e['end'] != e['start']:
            when = fact('Dates', span['short'])
        elif e['startTime']:
            when = fact('Time', event_time(e['start'], e['startTime'], e['endTime'], e.get('timezone')))
        else:
            when = fact('Date', span['short'])
        orgs = [plain(self.rec['activities'][s]['name']) for s in e['organisers'] if s in self.rec['activities']]
        if e['format'] == 'online':
            who = fact('Organiser', t(and_more(orgs))) if orgs else None
        else:
            who = fact('Venue', t(e['venue'] or e['locality'])) if (e['venue'] or e['locality']) else None
        return {'href': self.href('events', e['slug']), 'external': False, 'image': self.img.get(e['image'], 'photo'),
                'format': FORMAT_LABEL[e['format']], 'format_slug': e['format'],
                'disc': {'day': span['day'], 'month': f"{span['month']} {span['year']}", 'range': '–' in span['day']},
                'title': t(e['title']), 'sum': t(e['standfirst']) or None,
                'facts': [x for x in (when, fact('Type', t(e['type'])), who) if x]}

    def ext_card(self, x):
        """Another organisation's event: no page or photo of our own, linked straight to the organiser. Its tag says what
        ELIXIR-UK does for it (Sponsored, Supported or Recommended), where our own events show their format."""
        span = date_span(x['start'], x['end'])
        multi = x['end'] and x['end'] != x['start']
        time = plain(event_time(x['start'], x['startTime'], x['endTime'], x['timezone'])) if x['startTime'] and not multi else ''
        return {'href': x['url'] or None, 'external': True, 'image': None, 'format': t(x['role']), 'format_slug': 'role',
                'disc': {'day': span['day'], 'month': f"{span['month']} {span['year']}", 'range': '–' in span['day']},
                'title': t(x['title']), 'sum': t(x['summary']) or None,
                'facts': [y for y in (fact('Dates' if multi else 'Date', span['short']),
                                      fact('Time', time) if time else None,
                                      fact('Hosted by', t(x['host'])) if x['host'] else None,
                                      fact('Where', t(x['where'])) if x['where'] else None) if y]}

    # ------------------------------------------------------------------ the network (Explore the network page)
    # Rings, inside out: organisations (members, collaborators); communities, services and thematic areas; projects.
    WORDS = {'members': ('member', 'members'), 'collaborations': ('collaborator', 'collaborators'), 'activities': ('community', 'communities'),
             'services': ('service', 'services'), 'area': ('thematic area', 'thematic areas'), 'projects': ('project', 'projects')}
    # Thematic areas and collaborators are left out until their links are complete: add 'area' to the second ring
    # or 'collaborations' to the first to bring them back
    RINGS = [(('members',), 'Member organisations'),
             (('activities', 'services'), 'Communities and services'),
             (('projects',), 'Projects')]

    def node(self, kind, slug):
        """One record as a disc in an orbit: name, address and a small picture (icon or logo), or its first letter."""
        c = self.card(kind, slug)
        if not c:
            return None
        img = c['image']['small']['src'] if c['image'] else None
        return {'id': f'{kind}/{slug}', 'kind': kind, 'name': c['title'], 'href': c['href'], 'img': img, 'letter': c['initials'] or plain(c['title'])[:1],
                'logo': kind in ('members', 'collaborations', 'services', 'projects')}

    def network(self):
        """Everything for the Explore the network page: every public record and who links to whom. Read by assets/js/page-network.js,
        so addresses carry the base path (the build adds it to links in pages, not inside data)."""
        kinds = [kd for kinds, _ in self.RINGS for kd in kinds]
        nodes, links = {}, {}
        for kd in kinds:
            for slug in self.rec[kd]:
                n = self.node(kd, slug)
                if n:
                    nodes[n['id']] = {**n, 'href': BASEURL + n['href'], 'img': (BASEURL + n['img']) if n['img'] and n['img'].startswith('/') else n['img']}
        for nid in nodes:
            kd, slug = nid.split('/', 1)
            links[nid] = [f'{k}/{s}' for k, ss in self.g.links(kd, slug).items() for s in ss if f'{k}/{s}' in nodes]
        start = max(nodes, key=lambda i: len(links[i]))
        # Clusters for the layout: each takes a slice of the circle. Records with no links, and clusters too small to read
        # as one, share a last slice. The slices are not named: a cluster is a pattern in the links, not a group anyone runs.
        found = louvain({nid: set(links[nid]) for nid in nodes})
        sizes = {}
        for nid, g in found.items():
            if links[nid]:
                sizes[g] = sizes.get(g, 0) + 1
        big = [g for g, n in sorted(sizes.items(), key=lambda x: -x[1]) if n >= 5]
        groups = []
        for g in big:
            groups.append({'id': len(groups), 'size': sizes[g]})
        rest = len(groups)
        index = {g: i for i, g in enumerate(big)}
        for nid in nodes:
            nodes[nid]['group'] = index.get(found[nid], rest) if links[nid] else rest
        leftover = sum(1 for n in nodes.values() if n['group'] == rest)
        if leftover:
            groups.append({'id': rest, 'size': leftover})
        return {'nodes': nodes, 'links': links, 'start': start, 'groups': groups,
                'rings': [{'kinds': list(kinds), 'label': label} for kinds, label in self.RINGS],
                'kinds': {kd: {'one': self.WORDS[kd][0], 'many': self.WORDS[kd][1]} for kd in kinds},
                'count_nodes': len(nodes), 'count_links': sum(len(v) for v in links.values()) // 2, 'download': '/assets/elixir-uk-graph.jsonld',
                'description': 'Every member, community, service and project of ELIXIR-UK, and how they connect.', 'jsonld': None}

    def knowledge_graph(self, net):
        """The network as linked data (JSON-LD, schema.org types), published as /assets/elixir-uk-graph.jsonld and linked from
        Explore the network. Each record is identified by its address on elixiruknode.org; dct:relation joins linked records."""
        root = 'https://elixiruknode.org'
        types = {'members': 'Organization', 'collaborations': 'Organization', 'activities': 'Organization', 'services': 'SoftwareApplication',
                 'projects': 'ResearchProject', 'area': 'DefinedTerm'}
        roles = {'members': 'ELIXIR-UK member organisation', 'collaborations': 'ELIXIR-UK collaborator', 'activities': 'Community of practice',
                 'services': 'ELIXIR-UK endorsed service', 'projects': 'Project', 'area': 'Thematic area'}
        uri = lambda nid: root + net['nodes'][nid]['href'][len(BASEURL):]
        graph = [{'@id': uri(nid), '@type': types[n['kind']], 'name': plain(n['name']), 'url': uri(nid), 'additionalType': roles[n['kind']],
                  'relation': sorted(uri(x) for x in net['links'][nid])} for nid, n in net['nodes'].items()]
        return {'@context': {'@vocab': 'https://schema.org/', 'dct': 'http://purl.org/dc/terms/', 'relation': {'@id': 'dct:relation', '@type': '@id'}},
                '@id': f'{root}/network/', 'name': 'ELIXIR-UK knowledge graph',
                'description': 'Members, communities, services, projects, collaborators and thematic areas of ELIXIR-UK, the UK Node of ELIXIR, and how they link.',
                'dateModified': TODAY.isoformat(), '@graph': graph}

    def upcoming_with_external(self, up, external):
        # Our upcoming events and other organisations' events we advertise, in one list by date.
        # External ones link straight to the organiser and say who hosts them.
        ours = [{**self.event_card(e), 'start': e['start']} for e in up]
        theirs = [{**self.ext_card(x), 'start': x['start']} for x in external if (x['end'] or x['start']) >= TODAY]
        rows = sorted(ours + theirs, key=lambda r: r['start'])
        for r in rows:
            r.pop('start')
        return rows

    def event(self, e):
        past = not is_upcoming(e)
        multi = e['end'] and e['end'] != e['start']
        when = date_span(e['start'], e['end'])['long']
        time = event_time(e['start'], e['startTime'], e['endTime'], e.get('timezone'), e['end']) or None
        formats = {'online': 'Online', 'in-person': 'In person', 'hybrid': 'Hybrid – in person and online'}
        place = ', '.join(x for x in [e['venue'], e['street'], e['locality'], e['postcode']] if x)
        where = None if e['format'] == 'online' else (place or None)
        cost = f"{'£' if e['currency'] == 'GBP' else e['currency'] + ' '}{e['cost']:,.0f}" if e['cost'] > 0 else 'Free'
        cancelled = e['status'] == 'cancelled'
        call = e['type'] == 'Community Call'
        links = self.g.shown('events', e['slug'], e['display'])
        orgs = [self.rec['activities'][s] for s in e['organisers'] if s in self.rec['activities']]
        # Shown on the page unless 'Show speakers' is unticked; they stay linked to the event on their profiles either way
        speakers = [self.people_by_row[i] for i in e['speakers'] if i in self.people_by_row] if e['show_speakers'] else []
        # Club Community Calls: you take part by joining the Club, so its join link is the way in
        clubs = [o for o in orgs if 'Club' in o['tags'] and o['joinLink']]
        join = [{'href': o['joinLink'], 'club': t(o['name'])} for o in clubs] if call and not past and not cancelled else []

        def iso(d, tm):
            if not tm:
                return d.isoformat()
            h, m = map(int, tm.split(':'))
            return dt.datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo(e.get('timezone') or 'Europe/London')).isoformat()
        end_d = e['end'] or e['start']
        virtual = {'@type': 'VirtualLocation', 'url': e['registration'] or f"https://elixiruknode.org/events/{e['slug']}/"}
        physical = {'@type': 'Place', 'name': e['venue'] or e['locality'] or None, 'address': {'@type': 'PostalAddress', 'streetAddress': e['street'] or None,
                    'addressLocality': e['locality'] or None, 'postalCode': e['postcode'] or None, 'addressCountry': e['country'] or 'GB'}}
        also = [x for x in self.upcoming if x['slug'] != e['slug']][:3]
        return {
            'blocks': e['blocks'], 'sponsors': e['sponsors'], 'past': past, 'cancelled': cancelled, 'stop': needs_stop(e['title']), 'image': self.img.get(e['image'], 'photo'),
            'type': t(e['type']), 'type_slug': slugify(e['type']), 'format_label': formats[e['format']], 'online': e['format'] == 'online', 'hybrid': e['format'] == 'hybrid',
            'month': date_span(e['start'], e['end'])['month'], 'day': date_span(e['start'], e['end'])['day'], 'when': when, 'when_card': when if multi else date_parts(e['start'])['full'],
            'time': time, 'where': t(where) if where else None, 'cost': cost,
            'where_card': 'Online' if e['format'] == 'online' else (t(where) + (' and online' if e['format'] == 'hybrid' else '') if where else formats[e['format']]),
            'cta': 'Join in' if call else 'Register', 'join': join, 'standfirst': t(e['standfirst']) or None,
            'registration': e['registration'], 'programme': e['programme'], 'recording': e['recording'], 'slides': e['slides'],
            'speakers': [self.person(p) for p in speakers],
            'orgs': [{'href': f"/activities/{o['slug']}/", 'name': t(o['name']), 'icon': self.icon(o),
                            'sum': t(first_sentence(o['summary'])) or None, 'go': 'Find out how to join →' if o['joinLink'] else 'About this community →'} for o in orgs],
            'tabs': self.tabs('events', e['slug'], e['display'], skip=('people',), heading='Related'),
            'also': [{'href': self.href('events', x['slug']), 'date': date_parts(x['start'])['long'], 'title': t(x['title']), 'type': t(x['type']) + (' · Online' if x['format'] == 'online' else '')} for x in also],
            'description': plain(e['standfirst']) or None, 'share_image': self.img.share(e['image']),
            'jsonld': {
                '@context': 'https://schema.org', '@type': 'Event', 'name': plain(e['title']),
                'description': plain(e['standfirst']),
                'image': [e['image']] if e['image'] else None,
                'startDate': iso(e['start'], e['startTime']), 'endDate': iso(end_d, e['endTime'] or e['startTime']),
                'eventStatus': f"https://schema.org/{'EventCancelled' if cancelled else 'EventRescheduled' if e['status'] == 'rescheduled' else 'EventScheduled'}",
                'eventAttendanceMode': f"https://schema.org/{'OnlineEventAttendanceMode' if e['format'] == 'online' else 'MixedEventAttendanceMode' if e['format'] == 'hybrid' else 'OfflineEventAttendanceMode'}",
                'location': virtual if e['format'] == 'online' else [physical, virtual] if e['format'] == 'hybrid' else physical,
                'offers': {'@type': 'Offer', 'price': e['cost'], 'priceCurrency': e['currency'], 'url': e['registration'],
                           'availability': f"https://schema.org/{'SoldOut' if past or cancelled else 'InStock'}"},
                'organizer': {'@type': 'Organization', 'name': 'ELIXIR-UK', 'url': 'https://elixiruknode.org'},
                'performer': [{'@type': 'Person', 'name': plain(p['name'])} for p in speakers] or None,
            },
        }

    def webpage(self, pg):
        art = {'what-we-do': 'illustration-isometrics-mechanisms-working.svg',
               'new-members': 'illustration-isometrics-construction-robots.svg', 'data-management-planning-in-life-sciences-research': 'illustration-isometrics-data-life-cycle-dmp.svg',
               'recognition-badges': 'illustration-isometrics-training-copy-2.svg', 'call-for-services': 'illustration-isometrics-big-data-cloud.svg',
               'how-our-communities-of-practice-work': 'illustration-isometrics-team-rowing.svg'}.get(pg['slug'])
        toc = []
        sources = [pg['body']] + [b['body'] for b in pg['blocks'] if b['type'] == 'text']
        for src in sources:
            for line in re.findall(r'^##\s+(.+?)\s*#*\s*$', src, re.M):
                text = md_plain(line)
                if text:
                    toc.append({'id': slugify(text), 'text': t(text)})   # tools/finish.py gives each h2 this id
        return {'blocks': pg['blocks'], 'art': asset(art), 'legal': pg['slug'] in ('privacy-policy', 'terms-of-use'), 'toc': toc if len(toc) >= 3 else [],
                'description': pg['description'] or None, 'jsonld': None}

    # ------------------------------------------------------------------ opportunities
    @staticmethod
    def _when(d):
        if not d:
            return None
        return f"{date_parts(d.date())['full']}, {d:%H:%M}"

    def opp_image(self, o):
        # Resized and copied by the build (images.py), so the page never loads it from Baserow or WordPress
        return self.img.get(o.get('image'), 'logo') if o.get('image') else None

    @staticmethod
    def opp_href(o):
        # Other organisations' calls with nothing of ours to add link straight to the call (baserow.opportunities)
        return f"/opportunity/{o['slug']}/" if o.get('page', True) else o['apply']

    def opportunity_card(self, o):
        return {'href': self.opp_href(o), 'external': not o.get('page', True), 'title': t(o['title']), 'type': t(o['type']) or None,
                'deadline': date_parts(o['deadline'].date())['long'] if o['deadline'] else None,
                'funder': t(o['funder']) or None, 'amount': t(o['amount']) or None,
                'text': t(o['excerpt'] or first_sentence(o['body'], 200)) or None, 'image': self.opp_image(o)}

    def opportunities_index(self, opps):
        far = TODAY.replace(year=TODAY.year + 100)
        open_ = sorted([o for o in opps if o['open']], key=lambda o: o['deadline'])
        past = sorted([o for o in opps if not o['open']], key=lambda o: o['deadline'].date() if o['deadline'] else TODAY.replace(year=1900), reverse=True)
        return {'count': len(open_), 'open': [self.opportunity_card(o) for o in open_],
                'past': [self.opportunity_card(o) for o in past],
                'past_types': sorted({t(o['type']) for o in past if o['type']}), 'description': None, 'jsonld': None}

    def opportunity(self, o, opps):
        # Built around the reader's questions: is it open, how long is left, is it for me, how much, how to apply.
        # Facts in a row under the title; the text below with "On this page" and Apply beside it.
        d = o['deadline']   # in the call's own zone, so it reads as the call gives it: 17:00 CET, 23:59 BST
        if o['open']:
            left = (d.date() - TODAY).days
            status = 'Closes today' if left <= 0 else 'Closes tomorrow' if left == 1 else f'Closes in {left} days'
        else:
            status = None
        facts = [{'k': k, 'v': t(v), 'sub': sub} for k, v, sub in [
            ('Deadline', date_parts(d.date())['long'] if d else None, f'{d:%H:%M} {d:%Z}' if d else None),
            ('Funding', o['amount'], o['duration']), ('Type', o['type'], None), ('Offered by', o['funder'], None)] if v]
        # Contents: the closed sections (Scope, Eligibility…) and the headings, in the order they appear.
        # Sections get an id here; headings get theirs from tools/finish.py, or keep the one they have.
        body, toc = o['body'] or '', []
        def mark(m):
            if m.group(2) is not None:      # a closed section: <details class="acc"><summary>Scope</summary>
                text = plain(m.group(2))
                toc.append({'id': slugify(text), 'text': t(text)})
                return f'<details class="acc" id="{slugify(text)}"{m.group(1)}><summary>{m.group(2)}</summary>'
            text = plain(m.group(4))          # a heading: <h2 id="…">How to apply</h2>
            if text:
                found = re.search(r'\sid="([^"]+)"', m.group(3))
                toc.append({'id': found.group(1) if found else slugify(text), 'text': t(text)})
            return m.group(0)
        body = re.sub(r'<details class="acc"([^>]*)><summary>(.*?)</summary>|<h2([^>]*)>(.*?)</h2>', mark, body, flags=re.S)
        others = sorted([x for x in opps if x['open'] and x['slug'] != o['slug']], key=lambda x: x['deadline'])[:3]
        # The excerpt shows under the title only when the text doesn't already open with it
        lead = t(o['excerpt']) or None
        if lead and plain(body).startswith(plain(o['excerpt'])[:80]):
            lead = None
        return {
            'title': t(o['title']), 'stop': needs_stop(o['title']),
            'open': o['open'], 'status': status,
            'closed_text': None if o['open'] else ('This call closed on ' + date_parts(d.date())['long'] + '.' if d else 'This call has closed.'),
            'lead_text': lead, 'facts': facts,
            'apply': o['apply'] if o['open'] and o['apply'] else None,
            'body': body or None, 'toc': toc if len(toc) >= 3 else [],
            'others': [{'href': self.opp_href(x), 'external': not x.get('page', True), 'title': t(x['title']), 'type': t(x['type']) or None,
                        'deadline': date_parts(x['deadline'].date())['long']} for x in others],
            'description': plain(o['excerpt']) or None, 'share_image': self.img.share(o.get('image')),
            'jsonld': None,
        }
