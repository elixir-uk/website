"""RSS feeds for the newsletter (MailerLite reads them into its RSS blocks), written to feeds/ on every build:

- feeds/news.xml – stories and quick updates from the community, newest first
- feeds/opportunities.xml – open calls, closing soonest first
- feeds/events.xml – upcoming events, ours and the ones we advertise, soonest first

RSS has one date per item, pubDate, meant for when an item was published. MailerLite shows that date and sorts by
it, so for events and calls it would print a meaningless publication date. So the date that matters is written into
the item itself – at the start of the title and the description – and pubDate only keeps the order: the first item
gets the newest pubDate. In MailerLite, turn the RSS block's date off for the events and opportunities feeds.
"""
import datetime as dt
import email.utils
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from .common import BASEURL, CONFIG, ROOT, date_span, event_time, plain

SITE = (CONFIG.get('url') or '').rstrip('/') + BASEURL
UK = ZoneInfo('Europe/London')
OUT = ROOT / 'feeds'


def absolute(href):
    if not href:
        return SITE + '/'
    return href if href.startswith(('http://', 'https://')) else SITE + href


def rfc822(when):
    if isinstance(when, dt.date) and not isinstance(when, dt.datetime):
        when = dt.datetime(when.year, when.month, when.day, 9, 0, tzinfo=UK)
    return email.utils.format_datetime(when)


def item(title, link, description, when, image=None, category=None, guid=None):
    parts = [f'<title>{escape(plain(title))}</title>', f'<link>{escape(absolute(link))}</link>',
             f'<guid isPermaLink="{"false" if guid else "true"}">{escape(guid or absolute(link))}</guid>',
             f'<pubDate>{rfc822(when)}</pubDate>', f'<description>{escape(plain(description))}</description>']
    if category:
        parts.append(f'<category>{escape(category)}</category>')
    if image:
        src = absolute(image)
        kind = 'image/png' if src.lower().endswith('.png') else 'image/webp' if src.lower().endswith('.webp') else 'image/svg+xml' if src.lower().endswith('.svg') else 'image/jpeg'
        parts.append(f'<media:content url="{escape(src)}" medium="image" type="{kind}" />')
        parts.append(f'<enclosure url="{escape(src)}" type="{kind}" length="0" />')
    return '<item>' + ''.join(parts) + '</item>'


def channel(name, title, description, items):
    now = dt.datetime.now(UK)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/"><channel>'
           f'<title>{escape(title)}</title><link>{escape(SITE)}/</link><description>{escape(description)}</description>'
           f'<language>en-gb</language><lastBuildDate>{rfc822(now)}</lastBuildDate>'
           f'<atom:link href="{escape(SITE)}/feeds/{name}.xml" rel="self" type="application/rss+xml" />'
           + ''.join(items) + '</channel></rss>\n')
    OUT.mkdir(exist_ok=True)
    (OUT / f'{name}.xml').write_text(xml)


def in_order(n):
    """pubDates that keep the feed's own order: the first item is the newest."""
    now = dt.datetime.now(UK).replace(second=0, microsecond=0)
    return [now - dt.timedelta(minutes=i) for i in range(n)]


def write(v, news, events, external, opps, updates, today):
    # News and updates, newest first
    rows = []
    for n in news:
        img = v.img.get(n['image'], 'photo')
        src = (img or {}).get('large', {}).get('src') if img else None
        rows.append((n['date'], item(n['title'], v.href('news', n['slug']), n['excerpt'], n['date'], src, n['category'])))
    for u, card in zip(updates, v.update_cards(updates)):
        link = u['link'] or f"/news/updates/#{card['slug']}"
        rows.append((u['date'], item(u['title'], link, u['text'], u['date'], None, 'Update', guid=f"elixir-uk-update-{u['id']}")))
    rows.sort(key=lambda r: r[0], reverse=True)
    channel('news', 'ELIXIR-UK news and updates', 'Stories and quick updates from ELIXIR-UK and its community.', [r[1] for r in rows[:40]])

    # Upcoming events, soonest first: the date and time lead the title and the description
    ev = []
    for e in events:
        if (e['end'] or e['start']) < today or e['status'] == 'cancelled':
            continue
        when = date_span(e['start'], e['end'])
        time = plain(event_time(e['start'], e['startTime'], e['endTime'], e.get('timezone'), e['end']))
        where = 'Online' if e['format'] == 'online' else ', '.join(x for x in [e['venue'], e['locality']] if x) or 'In person'
        line = ' · '.join(x for x in [f"{when['weekday']} {when['long']}", time, where] if x)
        ev.append((e['start'], f"{when['short']} – {e['title']}", v.href('events', e['slug']), f"{line}. {e['standfirst'] or ''}".strip(), e['type']))
    for x in external:
        if (x['end'] or x['start']) < today or not x['url']:
            continue
        when = date_span(x['start'], x['end'])
        time = plain(event_time(x['start'], x['startTime'], x['endTime'], x['timezone'])) if x['startTime'] and not x['end'] else ''
        line = ' · '.join(y for y in [f"{when['weekday']} {when['long']}", time, x['where'], f"Hosted by {x['host']}" if x['host'] else ''] if y)
        ev.append((x['start'], f"{when['short']} – {x['title']}", x['url'], f"{line}. {x['summary']}".strip(), x['role']))
    ev.sort(key=lambda r: r[0])
    stamps = in_order(len(ev))
    channel('events', 'ELIXIR-UK upcoming events', 'Upcoming ELIXIR-UK events and community events we recommend, soonest first.',
            [item(t, link, d, stamps[i], None, cat) for i, (_, t, link, d, cat) in enumerate(ev)])

    # Open opportunities, closing soonest first: the deadline leads the description
    op = sorted([o for o in opps if o['open']], key=lambda o: o['deadline'])
    stamps = in_order(len(op))
    out = []
    for i, o in enumerate(op):
        d = o['deadline']
        deadline = f"Deadline {d:%A} {d.day} {d:%B %Y}" + (f", {d:%H:%M} {d.tzname()}" if (d.hour, d.minute) != (0, 0) else '')
        line = ' · '.join(x for x in [deadline, o['funder'], o['amount']] if x)
        out.append(item(f"{o['title']} – closes {d.day} {d:%b}", f"/opportunity/{o['slug']}/" if o.get('page', True) else o['apply'], f"{line}. {o['excerpt']}".strip(), stamps[i], None, o['type']))
    channel('opportunities', 'ELIXIR-UK opportunities', 'Open calls, funding and awards for the ELIXIR-UK community, closing soonest first.', out)
