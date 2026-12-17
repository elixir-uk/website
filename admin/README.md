# Content editor (Decap CMS)

Open `/admin/` on the site and sign in with a GitHub account. What people can do depends on their access to this repository:
- **Write access (Xènia and Joe):** draft and publish.
- **No access (Club leads and other contributors):** send drafts for review. They can't publish.

## How publishing works
1. **Save** creates a draft: a branch and a pull request, built and checked like any change.
2. Move it to **In review** on the Workflow board when it's ready.
3. Xènia or Joe **Publish** it: the pull request is merged and the site updates in a couple of minutes.

## Drafts from Club leads
1. They sign in with their own GitHub account. The first time, the editor asks to make a copy of the repository in their account.
   Don't add them to the repository: with write access they could publish.
2. They write the story or event, save it and move it to **Ready to Review**. That opens a pull request here.
3. Xènia or Joe open it under **Pull requests** on GitHub (it doesn't show on our Workflow board), check it, and press
   **Squash and merge** to publish or leave a comment to ask for changes. Someone's first one may need **Approve and run** to start the check.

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
