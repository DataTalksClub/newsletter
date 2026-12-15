# DataTalks.Club Weekly: newsletter archive

Static archive of every issue of the DataTalks.Club Weekly newsletter, published with GitHub Pages at
**https://datatalksclub.github.io/newsletter/**. It replaces the Mailchimp campaign archive. This repository is an
archive: never delete it or rewrite history.

- Plain HTML, no JavaScript framework, no analytics, no tracking pixels.
- Links are the original destinations, with no click-tracking wrappers.
- Unsubscribe/preferences/forward links, merge tags and preheader filler are removed.
- Images are copied into `images/` so the archive does not depend on the sending platform.
- See [COVERAGE.md](COVERAGE.md) for the issue number to source table.

## Layout

The site is a Jekyll site built with [rustkyll](https://github.com/alexeygrigorev/rustkyll)
(a fast Jekyll-compatible builder; see how
[mediakit](https://github.com/DataTalksClub/mediakit) uses it). No Jekyll plugins,
no themes: layouts and one index page plus a collection of issues.

```
_config.yml                 title, url, baseurl (/newsletter), issues collection
_layouts/default.html       site chrome: head, styles, top bar
_layouts/issue.html         one archived email: meta line, content, pager, footer
index.html                  the archive index (newest first, filter box)
404.html / robots.txt       not-found page, crawler hint with the sitemap URL
_issues/<slug>.html         one file per issue: YAML front matter + cleaned email
images/                     downloaded images, content-addressed (sha1 of source URL)
tools/clean.py              email -> clean archive HTML (needs beautifulsoup4, lxml; Pillow optional)
tools/archive.py            shared front-matter writer for the import tools
tools/add_issue.py          add one issue after a send (HTML file in, _issues file out)
tools/import_relay.py       pull a sent Weekly issue straight from Relay (see below)
tools/import_mailchimp.py   one-off backfill from the Mailchimp API (already run)
.github/workflows/ci.yml         PR check: rustkyll build + sanity checks
.github/workflows/pages.yml      build with rustkyll, deploy to GitHub Pages on push to main
.github/workflows/relay-import.yml  weekly pull of the latest sent issue (needs RELAY_API_KEY)
```

Slugs: weekly issues are `weekly-N`; anything else is `YYYY-MM-DD-title`.

## Build locally

```bash
uvx rustkyll build --destination /tmp/site   # writes /tmp/site
python3 -m http.server -d /tmp/site          # http://localhost:8000
```

## Add a new issue after a send

From Relay (the usual case since the November 2026 migration; needs a Relay
admin API key). Run this after each Monday send:

```bash
python3 -m pip install beautifulsoup4 lxml Pillow
RELAY_URL=https://relay.datatalks.club RELAY_API_KEY=<admin key> \
  python3 tools/import_relay.py --number 307
git checkout -b issue-307 && git add _issues images && git commit -m "Add issue #307"
gh pr create --fill     # CI builds the site; merge to publish
```

`--number N` finds the sent campaign carrying `#N` in the email header and
archives it as `_issues/weekly-N.html`; `--latest` takes the newest sent
weekly issue; `--campaign-id C` imports one campaign by id (with `--date` and
`--title` for headerless stand-alones). Existing slugs are refused unless
`--force` is given. The script prints the COVERAGE.md row to append.

From an HTML file (e.g. a forwarded send):

```bash
python3 tools/add_issue.py --number 307 --date 2026-12-14 \
    --title "Subject line of the issue" --html path/to/sent.html
```

`--html` is the HTML as sent (`-` reads stdin). For a stand-alone sponsor email omit `--number`
(`--kind standalone`). Use `--source <url>` to record an original public URL.

The Relay import workflow runs on Tuesdays at 08:31 UTC and can also be
dispatched on `main`. After a successful import it pushes any new files and
dispatches the existing Pages workflow on `main`. Re-running the import also
retries publication if the latest issue is already archived. Use the commands
above for backfills. Regular pushes to `main` also trigger Pages.

## Publishing and domain

- Pages source: GitHub Actions (`pages.yml`), built with rustkyll 0.4.6 into `_site`.
- The site lives at the project path **https://datatalksclub.github.io/newsletter/**
  (repository `DataTalksClub/newsletter`). There is no custom domain and no DNS
  record: internal links use the `/newsletter` base path and issue images are
  page-relative, so the whole site works from the subpath.
