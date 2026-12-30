# ELIXIR-UK website (test rebuild)

A static rebuild of [elixiruknode.org](https://elixiruknode.org) with Jekyll. Live test: https://elixir-uk.github.io/website/

## How a build works

Every push and every night runs three steps. **If any step finds a problem, nothing is published**, and the problem is listed in the Actions run summary.

| Step | What it does | Stops the build when |
|---|---|---|
| 1. `tools/prepare.py` | Reads the content files, and the records and people from Baserow. Checks every field, builds the knowledge graph, resizes images and writes what each page shows into `_data/gen/`. | A content file is wrong: missing title, a date that isn't a date, an unknown event format… |
| 2. `jekyll build` | Turns the templates and that data into pages. Liquid runs in **strict mode**. | A template uses a value that doesn't exist (named with file and line). |
| 3. `tools/finish.py` | Adds the base path to links, builds the search index and checks every internal link and image. | A link made by a template is broken. Broken links inside text written in the CMS are listed as warnings. |

The templates contain no logic beyond "print this, repeat that". Anything that needs working out (who leads a Club, which stories belong to an organisation, upcoming or past) happens in Python, in `tools/sitebuild/`.

## Where things live

| What | Where | Edited in |
|---|---|---|
| News and stories | `collections/_news/*.md` | the CMS |
| Events | `collections/_events/*.md` | the CMS |
| Main pages – Home, Who we are, Join in, People, and the introductions on list pages | `_data/home.json`, `_data/about.yml`, `join-in.md`, `_data/people_page.yml`, `_data/list_pages.yml` | the CMS (Main pages) |
| Other pages (What we do, Become a member, Privacy Policy …) | `collections/_webpages/*.md` | the CMS (Other pages) |
| Menu, footer, contact details and social media, links to forms | `_data/navigation.json`, `footer.json`, `site.json`, `forms.yml` | the CMS (Site settings) |
| Services, members, projects, communities, collaborators, thematic areas, opportunities | read from Baserow at build time; a record shows when **Public** is ticked | Baserow |
| Long page text for those records (community, service, project and opportunity pages) | `_records/<kind>/<name>.md` – without a file, the page shows Baserow's description | GitHub |
| People | read from Baserow at build time – shown when **Public** is ticked and **Consent status** is "Given"; published profiles are also kept in `_baserow/people/` | Baserow |
| Coordination office grants (How we are funded page) | Baserow Projects rows with **Coordination office grant** ticked; they never appear as projects | Baserow |
| Where members are (member maps, city on member cards) | Baserow Members fields **City**, **Latitude** and **Longitude** (decimal degrees); until all three are filled in, `_data/member-locations.json` is used, and a member in neither is left off the maps with a build warning | Baserow |
| Past focus groups | Baserow Activities with **Activity status** "Past": listed at the foot of Communities, with a closed note on their page | Baserow |
| Service labels, icons, display rules | `_data/*.json` | GitHub |
| Explore the network (`/network/`) and the knowledge graph download (`/assets/elixir-uk-graph.jsonld`, JSON-LD with schema.org types) | worked out on every build from the link fields between members, communities, services and projects; thematic areas and collaborators are left out until their links are complete (`RINGS` in `tools/sitebuild/views.py`) | Baserow |
| Logos | SVG logos are trimmed to their drawing at build time (`tools/sitebuild/images.py`), so a logo made on a square canvas with wide margins still shows at a readable size | Baserow or GitHub |
| How we are funded – the text, and notes under grants (`/about/funding/`; pointer on About; short note on Projects) | `_data/funding.yml` | the CMS (Main pages) or GitHub |
| Page templates | `_layouts/`, `_includes/`, `index.html`, `about.html`, `*/index.html` | GitHub |
| Styles | `_sass/` – one file per component, and one per page (applies only to that page) | GitHub |
| Scripts | `assets/js/` – one file per component or page | GitHub |

Front matter of a story or event (the block between `---` lines) can also list:

- `excerpt:` (stories) or `standfirst:` (events) one or two written sentences. Always needed: the site never takes the start of the text instead;
- `start:`, `end:`, `timezone:` (events) all always needed. One day shows the date and times; several days show the dates only;
- `organisers:` (events) the communities running it, one or more. `place:` is ignored for online events;
- `related:` records it links to, by kind and slug, for example `members: [university-of-oxford]`;
- `keep_organisations: true`, under `related:`, for an item **about** the organisations it tags. Without it, a story tagged with a person *and* their organisation drops the organisation – it is there because of the person;
- `display:` `hide` or `show` linked records on this page only (see `_data/display-rules.json`).

Old WordPress addresses of opportunities are kept in `_data/opportunity-addresses.json`; new opportunities get an address from their title.

## How the design works

The brand's round shapes sit inside a strict grid: the organic side and the data side of ELIXIR-UK together.

- **Figures** sit in whole rings (`_sass/components/_rings.scss`) – never part-filled, as the counts have no total.
- **Stories and upcoming events** are photo cards (`_includes/photo-card.html`): the photo under the sliding blue overlay, then a row of facts. Events add a round date disc and say on the photo whether they are online, hybrid or in person. Every hover effect is triggered by the whole card.
- **Past events** are compact cards with the date in a circle.
- **The logo's chain of growing circles** marks the Join in steps and the reading progress on stories.
- **The network** is laid out in rings by kind; the Louvain method finds groups of closely linked records, and each group takes a slice of the circle. The groups are a pattern in the links, so they are not named.
- **Motion** – cards rising into view, the hero orbit turning with the scroll – is switched off for anyone whose device asks for reduced motion.

## Editing in the CMS, with review

Stories, events and pages are edited in [Decap CMS](https://decapcms.org) at `/admin/` (set-up: `admin/README.md`).

1. **Save** makes a draft: its own branch and pull request, built and checked like any change.
2. Drafts move across the **Workflow** board: Draft → In review → Ready.
3. Xènia or Joe **publish**: the pull request is merged and the site updates in a couple of minutes.

Text is Markdown. Where Markdown isn't enough, the **+** menu in the editor adds a button, a note panel, a picture with a caption, a YouTube
video or a publication with a DOI (with a button to copy the citation). By hand:
- a button: `[Fill in the form](https://…){: .btn}`
- a note panel: a quote followed by `{: .note}`
- accordions and tabs: **Sections** in the editor (`blocks:` in the file).
- an agenda: start each line with a time – `10:00 Session one – Welcome` or `10:00 – 11:30 …` – and write the details, lists and
  `Chair:` or `Speakers:` lines under it. Two or more time lines make an agenda; a slot named lunch, coffee, break or registration
  is shown as a short break line, and a `####` heading starts a new group.
- sponsors on an event: **Sponsors** in the editor (`sponsors:` in the file) – name, logo, link and an optional tier. Sponsors with
  the same tier, one after another, are grouped under it; without tiers the logos form one grid at the end of the page.
- an All Hands with its own microsite ([elixir-uk/all-hands](https://github.com/elixir-uk/all-hands)): put the year's address,
  e.g. `https://elixir-uk.github.io/all-hands/2026/`, in **Programme link**. The page shows a Programme button, and the build
  reads that year's data file and links everyone who speaks or chairs a session to the event, if they have a profile here.
  Keep the programme on the microsite only; the event page keeps the summary, FAQs and sponsors.

People are tagged with a picker that shows names but stores numbers, so a story follows the person even if their name or address changes.
The picker's lists come from `/assets/cms-index.json`, which the build publishes (published profiles only).

## Addresses and search engines

- Every page keeps its WordPress address (`/event/…`, `/service/…`, `/news/2025/…`). The build checks all of
  them against `tools/wordpress-urls.txt` and stops if one goes missing.
- Anything that moves goes in `_redirects` (`/old/ /new/ 301`), which the build turns into pages that forward to the new address.
- The build writes `sitemap.xml` and `robots.txt`. `indexable: false` in `_config.yml` keeps the test site out of
  search engines; set it to `true` on the real domain.
- The test site lives under `/website`, set by `BASEURL` in `.github/workflows/deploy.yml`. On the real domain,
  empty it there. `_config.yml` has no base path, so a local preview works at http://127.0.0.1:4000/.

## When Baserow changes reach the site

The site rebuilds every night at 03:17 (UK winter time) with whatever Baserow holds then, and on every push to `main`. For a change that can't wait, open Actions › Build and deploy › Run workflow on `main`; the site updates about two minutes later. There is deliberately no automatic rebuild on each Baserow edit, so there's time to spot a mistake before it goes live.

Link fields work the same way: a link added or removed in Baserow changes Explore the network, its groups and the knowledge graph download at the next build. A link entered on either record counts for both.

## If something breaks

communications@elixiruknode.org gets an email with what went wrong and a link to the run, each time it happens. GitHub calls a small Google script to send it (its address is the `ALERT_URL` secret, kept in the "live" environment), so it doesn't depend on anyone's GitHub account. To check it works: Actions › Build and deploy › Run workflow, and tick "Only send a test".

- **Baserow is down, or its token stopped working.** The site is still built and published, from its own copy in `_baserow/`: one file per record, with its photo or logo, refreshed after every published build. The copy holds only what the pages show.
- **Two public rows share an address.** The site is still published: the second row gets its number added to its address, and the build summary asks for a Permalink of its own.
- **A lot vanished from Baserow.** If more than three records of one kind and more than 10% of them disappear between two builds, nothing is published. If it was on purpose: Actions › Build and deploy › Run workflow, and tick "Many records were removed on purpose".
- **Someone withdraws consent.** Change it in Baserow: their page and their file in `_baserow/` go at the next build (run the workflow to do it at once). If Baserow is down, delete their files in `_baserow/people/`. Earlier versions stay in the repository's history and in the monthly zips.
- **GitHub itself is gone.** The first published build of each month makes a zip under Releases, replacing last month's. The same Google script copies each one to the team's Google Drive, where they are all kept. Put its `site/` folder on any web host and point elixiruknode.org at it. `repository/` has everything needed to carry on editing somewhere else.
- **Going back to an older version of a story or page.** Open the file on GitHub › History.
- **Giving up Baserow for good.** The records in `_baserow/` can be edited by hand: remove the `BASEROW_TOKEN` secret and the `SOURCE` line of the `alert` job, and every build uses them. Private fields are not in the copy, so export Baserow first.

Pictures over 2 MB in `assets/uploads` stop the build: the repository keeps every version for good, so resize photos to about 2000 pixels wide first.

## Working on it locally

```sh
pip install -r tools/requirements.txt
bundle install
export BASEROW_TOKEN=…                            # a read-only Baserow database token – never commit it. Without it, the copy in _baserow/ is used
python3 tools/prepare.py && bundle exec jekyll serve   # then open http://127.0.0.1:4000/
# PEOPLE_SOURCE=sample …                          # invented people, only for working offline
```

## Credits

Built by Xènia Pérez Sitjà with Claude (Anthropic) as a coding assistant.
