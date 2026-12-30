"""Step 3 of the build, after Jekyll: finish the pages and check them.

    python3 tools/finish.py

1. Adds the site's base path to internal links (only needed on the test address, /website/).
   Templates and content write plain addresses such as /news/my-story/.
2. Stamps stylesheet and script addresses with the build number, so visitors get the new versions.
   Gives every <h2> an id, so "On this page" links and shared #links work.
3. Replaces WordPress counters ([member_counter] …) with today's figures.
4. Builds the search index (Pagefind).
5. Checks every internal link and image in the built site:
   - a broken link made by a template stops the build – nothing is published;
   - a broken link inside text written in the CMS is listed as a warning, so it can be fixed in the content.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
from collections import defaultdict

from bs4 import BeautifulSoup

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from sitebuild.common import BASEURL, CONFIG, GEN, ROOT, clean_file_name, plain, slugify  # noqa: E402

SITE = ROOT / '_site'
ATTR = re.compile(r'\b(href|src|poster|action)="(/(?!/)[^"]*)"')
H2 = re.compile(r'<h2(?![^>]*\sid=)([^>]*)>(.*?)</h2>', re.S)


VERSION = os.environ.get('GITHUB_RUN_ID') or str(int(__import__('time').time()))


OLD_FILE = re.compile(r'https?://(?:www\.)?elixiruknode\.org/wp-content/uploads/[^"\'\s)]*?/([^/"\'\s)?#]+)(?=["\'\s)?#])')
EMPTY_THEAD = re.compile(r'<thead>\s*<tr>(?:\s*<th>(?:\s|&nbsp;|\xa0)*</th>)*\s*</tr>\s*</thead>')
LOCAL_COPIES = {p.name for p in (ROOT / 'assets/uploads').iterdir()} if (ROOT / 'assets/uploads').exists() else set()


def finish_page(html, stats):
    # Files copied from WordPress are served from the site itself, so nothing depends on WordPress
    html = OLD_FILE.sub(lambda m: f'/assets/uploads/{clean_file_name(m.group(1))}' if clean_file_name(m.group(1)) in LOCAL_COPIES else m.group(0), html)
    # A new address for the stylesheet and scripts on every build, so browsers don't keep an old copy
    html = re.sub(r'((?:href|src)="/assets/(?:css|js)/[^"?]+)"', rf'\1?v={VERSION}"', html)
    if BASEURL:
        html = ATTR.sub(lambda m: m.group(0) if m.group(2).startswith(BASEURL + '/') else f'{m.group(1)}="{BASEURL}{m.group(2)}"', html)
    # Tables in page text scroll sideways inside a frame on narrow screens; a header row with nothing in it is dropped
    html = EMPTY_THEAD.sub('', html)
    html = re.sub(r'(?<!<figure class="table-wrap">)<table>(.*?)</table>', r'<div class="table-wrap" role="region" aria-label="Table" tabindex="0"><table>\1</table></div>', html, flags=re.S)
    html = H2.sub(lambda m: f'<h2{m.group(1)} id="{slugify(plain(m.group(2)))}">{m.group(2)}</h2>' if plain(m.group(2)) else m.group(0), html)
    for code, key in [('member_counter', 'members'), ('people_counter', 'people'), ('service_counter', 'services'), ('project_counter', 'projects')]:
        html = html.replace(f'[{code}]', f'<span class="stat">{stats[key]}</span>')
    return html


def target_exists(path):
    path = path.split('#')[0].split('?')[0]  # ignores ?v= build stamps
    if BASEURL and path.startswith(BASEURL + '/'):
        path = path[len(BASEURL):]
    f = SITE / path.lstrip('/')
    return f.is_file() or (f / 'index.html').is_file()


def main():
    stats = json.loads((GEN / 'site.json').read_text())['stats']
    pages = sorted(SITE.rglob('*.html'))
    for p in pages:
        p.write_text(finish_page(p.read_text(), stats))

    subprocess.run([sys.executable, '-m', 'pagefind', '--site', str(SITE)], check=True)

    # Sitemap and robots.txt for search engines (the test site asks not to be indexed at all)
    root = CONFIG['canonical_root'].rstrip('/')
    urls = sorted('/' + str(p.relative_to(SITE)).replace('index.html', '') for p in pages
                  if not p.is_relative_to(SITE / 'pagefind') and p.name == 'index.html' and '/search/' not in '/' + str(p.relative_to(SITE)))
    (SITE / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + ''.join(f'  <url><loc>{root}{u}</loc></url>\n' for u in urls) + '</urlset>\n')
    (SITE / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {root}/sitemap.xml\n' if CONFIG.get('indexable')
                                     else 'User-agent: *\nDisallow: /\n')

    # Every WordPress address must still work, or be listed in _redirects
    moved = {}
    for line in (ROOT / '_redirects').read_text().splitlines():
        parts = line.split()
        if len(parts) >= 2 and not line.startswith('#'):
            moved[parts[0]] = parts[1]
    lost = []
    for line in (ROOT / 'tools/wordpress-urls.txt').read_text().splitlines():
        if not line.startswith('/'):
            continue
        if target_exists(line) or (line in moved and target_exists(moved[line])):
            continue
        lost.append(line)

    # GitHub Pages can't send real redirects, so each moved address gets a small page that forwards
    # visitors (and tells search engines the new address is the one to keep)
    for old, new in moved.items():
        out = SITE / old.strip('/') / 'index.html'
        if old.endswith('/') and not out.exists():
            to = BASEURL + new
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>Moved</title>'
                           f'<link rel="canonical" href="{root}{new}"><meta name="robots" content="noindex">'
                           f'<meta http-equiv="refresh" content="0; url={to}"></head>'
                           f'<body><p>This page has moved to <a href="{to}">{root}{new}</a>.</p></body></html>\n')

    errors, warnings = defaultdict(set), defaultdict(set)
    leftovers = []
    for p in pages:
        if p.is_relative_to(SITE / 'pagefind'):
            continue
        html = p.read_text()
        page = '/' + str(p.relative_to(SITE)).replace('index.html', '')
        soup = BeautifulSoup(html, 'lxml')
        if re.search(r'Liquid (syntax )?error|\{\{|\{%', soup.get_text()):
            leftovers.append(page)
        for el in soup.select('a[href], img[src], link[href], script[src]'):
            url = (el.get('href') if el.name in ('a', 'link') else el.get('src')) or ''
            if url.strip() == '':
                (warnings if el.find_parent(attrs={'data-content': True}) else errors)['(empty link)'].add(page)
                continue
            if not url.startswith('/') or url.startswith('//') or url.startswith(f'{BASEURL}/pagefind/') or url.startswith('/pagefind/'):
                continue
            if target_exists(url):
                continue
            bucket = warnings if el.find_parent(attrs={'data-content': True}) else errors
            bucket[url].add(page)

    lines = ['## Checks on the built site', f'- {len(pages)} pages checked', f'- {len(urls)} addresses in the sitemap']
    if lost:
        lines += ['', f'### {len(lost)} WordPress addresses no longer work – add them to _redirects or restore the page', *[f'- {u}' for u in lost]]
    if leftovers:
        lines += ['', '### Unprocessed template code on these pages', *[f'- {x}' for x in leftovers]]
    if errors:
        lines += ['', f'### {len(errors)} broken links made by templates – nothing was published',
                  *[f'- {u} (on {", ".join(sorted(ps)[:3])}{" …" if len(ps) > 3 else ""})' for u, ps in sorted(errors.items())]]
    if warnings:
        lines += ['', f'### {len(warnings)} broken links inside content written in the CMS – please fix',
                  *[f'- {u} (on {", ".join(sorted(ps)[:3])}{" …" if len(ps) > 3 else ""})' for u, ps in sorted(warnings.items())]]
    text = '\n'.join(lines) + '\n'
    print(text)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as f:
            f.write(text)
    return 1 if errors or leftovers or lost else 0


if __name__ == '__main__':
    sys.exit(main())
