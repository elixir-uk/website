# Content editor (Decap CMS)

Open `/admin/` on the site and sign in with a GitHub account that has access to this repository:

| Who | Access on GitHub | What they can do |
| --- | --- | --- |
| Xènia and Joe | Admin or Maintain | Write, review and publish |
| Club leads | Write | Write and send for review. The Publish button is hidden, and the "Protect main" rule stops them publishing |

## How publishing works
1. **Save** creates a draft: a branch and a pull request, built and checked like any change.
2. Move it to **In review** when it's ready.
3. Xènia or Joe check it on the Workflow board and **Publish** it: the site updates in a couple of minutes. To ask for changes, move it back to **Draft**.

Anyone with access can open and edit anyone's draft.

## What protects the live site
- **The "Protect main" rule** (Settings › Rules › Rulesets) only lets Admin, Maintain and the nightly save's deploy key change `main`.
- **The "live" environment** (Settings › Environments) holds the keys (`BASEROW_TOKEN`, `ALERT_URL`, `SITE_KEY`) and only works on `main`.
  Don't keep them as repository secrets: anyone with Write access could use those from a branch.

## One-off set-up: the login helper
Signing in with GitHub needs a small helper that holds the GitHub app's secret. We use the free
[sveltia-cms-auth](https://github.com/sveltia/sveltia-cms-auth) Cloudflare Worker (it works for Decap too):
1. In Cloudflare (the shared account), the Worker `website-login` runs its `src/index.js`, pasted in by hand.
2. In GitHub (elixir-uk organisation settings › Developer settings › OAuth apps), the app "ELIXIR-UK website editor" has
   the Worker's address followed by `/callback` as its callback URL.
3. The Worker's variables are `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` (as a secret) and `ALLOWED_DOMAINS`, the site's domains.
4. The Worker's address is in `admin/config.yml` under `backend: base_url`.

## Working on your own computer
`npx decap-server` in the repository, then open the site locally at `/admin/` – no login needed.
