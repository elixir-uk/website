# ELIXIR-UK website – notes for Claude

The ELIXIR-UK website (elixiruknode.org), rebuilt from WordPress as a static Jekyll site. Owner: Xènia Pérez Sitjà (Coordination office). Test site: https://elixir-uk.github.io/website/ (hidden from search engines). The README has the full detail; this file is the short version plus the house rules.

## How it builds

Three checked steps, run by `.github/workflows/deploy.yml` on every push, nightly and on a Baserow webhook. Only `main` is published.

1. `python3 tools/prepare.py` – modules in `tools/sitebuild/`. Reads and checks content, fetches people, builds the links between records, resizes images, writes `_data/gen/` and page stubs (both generated, never committed).
2. `bundle exec jekyll build` – Liquid in strict mode: a missing value stops the build.
3. `python3 tools/finish.py` – base path, heading ids, search (Pagefind), sitemap, and a check of every link, image and old WordPress address.

Templates only print prepared data. Put logic in Python, not Liquid. Variables inside includes start with `_` so they don't overwrite page variables.

Run locally:

```sh
pip install -r tools/requirements.txt
bundle install
export BASEROW_TOKEN=…                      # never commit the token
python3 tools/prepare.py && bundle exec jekyll serve   # http://127.0.0.1:4000/
# Locally there's no /website base path: the deploy workflow sets BASEURL=/website for the test site.
```

`PEOPLE_SOURCE=sample` uses invented people for offline work only. Never publish or commit anything built with it.

## Where things live

- Stories, events, pages: `collections/_news`, `_events`, `_webpages` – Markdown with `blocks:` (accordion, tabs) in front matter. Edited in Decap CMS at `/admin/`; every change is a pull request reviewed by Xènia or Joe.
- Records (people, members, services, projects, communities, grants): Baserow, database "Website" (412171) – the single source of truth. The site decides what each record shows (`_data/display-rules.json`).
- The build reads records, people, grants and opportunities from Baserow (`tools/sitebuild/baserow.py`) with the read-only `BASEROW_TOKEN`. A record shows when Public is ticked; a person also needs Consent status "Given". Long page text lives in `_records/<kind>/<name>.md`.
- How we are funded (`/about/funding/`, pointer on About, note on Projects): text in `_data/funding.yml`; the grants come from Baserow Projects rows with "Coordination office grant" ticked.
- Styles: `_sass/` – `_global.scss`, `components/`, and `pages/` (each scoped to one page type with `:where(.pg-x)`).

## Rules

- The only personal data in the repository is what the site already publishes: consented profiles and their photos, in `_baserow/people/`, written by the build (`tools/sitebuild/backup.py`). Never commit raw Baserow rows, a WordPress export, or anyone's email or private fields.
- `_baserow/` is the site's copy of Baserow, used when Baserow can't be read. Don't edit it by hand while Baserow is the source.
- Don't change anything in WordPress or Baserow without Xènia's explicit go-ahead.
- Every page keeps its WordPress address. Anything that moves gets a line in `_redirects`.
- Organisation rule: when a story or event tags a person and that person's organisation, the organisation tag is dropped unless `related:` has `keep_organisations: true`.
- Events: start, end and time zone are always needed. One day shows date and times; several days show dates only. Every organising community goes in `organisers:`.
- Excerpts are always written, never taken from the start of the text.
- Commits: authored as `Xènia Pérez Sitjà <sitjart@users.noreply.github.com>`, one short line, no description body, no Claude attribution (no Co-Authored-By, no session links, no "Generated with"). Claude is credited in the README only.

## Writing style for anything on the site

British English. Spaced en dashes ( – ), never em dashes. No Oxford comma. Numbers under ten spelled out. Sentence case for headings and labels. "Node" capitalised when it means an ELIXIR Node. ELIXIR is "Europe's infrastructure for bioscience research data objects". Plain, direct, no marketing language.
