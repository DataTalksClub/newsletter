#!/usr/bin/env python3
"""Pull a sent DataTalks.Club Weekly issue from Relay into the archive.

    RELAY_URL=https://relay.datatalks.club RELAY_API_KEY=<admin key> \\
        python3 tools/import_relay.py --number 307

Finds the sent Relay campaign for the issue (Relay newsletter-issue record
when it exists, otherwise the campaign whose email header carries ``#N``),
cleans its HTML exactly like tools/add_issue.py, downloads new images into
images/, and writes _issues/weekly-N.html (stand-alones become
<date>-<slug>.html). Then rebuild the site and open a PR; merging to main
publishes the site.

Selection:
  --number N      the weekly issue to import (matches ``#N`` in the email)
  --latest        the highest-numbered sent weekly issue found
  --campaign-id C import one campaign by id (with --number N to name it)
  --scan N        how many of the most recent campaigns to scan (default 1000;
                  newest-first, stops at the first batch with a match)

Only campaigns sent to the DataTalks list (client 8, audience 1, status sent)
are considered; ``[TEST]`` subjects and the self-test variants are skipped.
When several batches carried the same issue, any one of them is archived.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive import local_links, slugify, write_issue  # noqa: E402
from clean import clean  # noqa: E402

HEADER = re.compile(r"#(\d+)\s*·\s*([A-Z][a-z]+\s+\d{1,2},\s+\d{4})")
MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"], 1)}


def api(base, key, path):
    req = urllib.request.Request(
        base.rstrip("/") + path,
        headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                 "User-Agent": "newsletter-archive/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def campaigns(base, key, limit=100, offset=0):
    return api(base, key, f"/api/admin/campaigns?limit={limit}&offset={offset}")


def all_recent(base, key, scan):
    """Most recent ``scan`` campaigns, newest first (the API lists oldest first).

    Pages newest-first so a later ``--latest``/``--number`` search can stop
    early instead of downloading the whole window. Empty test/load-test sends
    (no ``#N`` header) are skipped by ``pick``, not here.
    """
    total = campaigns(base, key, limit=1, offset=0).get("total", 0)
    scan = min(scan, total)
    out, offset, scanned = [], total, 0
    while scanned < scan:
        limit = min(100, scan - scanned)
        offset -= limit
        page = campaigns(base, key, limit=limit, offset=offset)
        items = page.get("items", [])
        if not items:
            break
        out.extend(reversed(items))
        scanned += len(items)
        if len(items) < limit:
            break
    return out


def search_recent(base, key, scan, number=None):
    """Newest-first candidate search; stops at the first batch with a match.

    ``scan`` caps the total rows inspected. Returns ``(candidates, scanned)``
    where candidates are ``pick`` matches in scan order (newest first).
    """
    total = campaigns(base, key, limit=1, offset=0).get("total", 0)
    scan = min(scan, total)
    offset, scanned = total, 0
    while scanned < scan:
        limit = min(100, scan - scanned)
        offset -= limit
        page = campaigns(base, key, limit=limit, offset=offset)
        items = page.get("items", [])
        if not items:
            break
        scanned += len(items)
        batch = list(reversed(items))
        found = pick(batch, number)
        if found:
            return found, scanned
        if len(items) < limit:
            break
    return [], scanned


def is_candidate(c):
    return (c.get("client_id") == 8 and c.get("audience_id") == 1
            and c.get("status") == "sent"
            and not (c.get("subject") or "").startswith("[TEST]"))


def header_of(html):
    m = HEADER.search(html or "")
    if not m:
        return None, None
    number = int(m.group(1))
    month, day, year = re.match(r"([A-Za-z]+)\s+(\d{1,2}),\s+(\d{4})", m.group(2)).groups()
    return number, f"{year}-{MONTHS[month]:02d}-{int(day):02d}"


def pick(cands, number=None):
    """Match campaigns carrying ``#N`` in the email header; prefer full sends."""
    matches = []
    for c in cands:
        if not is_candidate(c):
            continue
        n, date = header_of(c.get("html_body") or "")
        if n is None:
            continue
        if number is not None and n != number:
            continue
        tags = c.get("include_tags") or []
        testy = any("self-test" in t for t in tags)
        matches.append((testy, bool(tags), c["id"], c, n, date))
    matches.sort()
    return [(c, n, d) for _, _, _, c, n, d in matches]


def import_campaign(c, number, date, args):
    body, preview_text, failed = clean(c["html_body"], local_links(), all_hosts=True)
    subj = args.title or c.get("subject") or ""
    date = args.date or date
    if number is not None:
        slug = f"weekly-{number}"
        title = subj
    else:
        title = subj or f"Stand-alone email {date}"
        slug = f"{date}-{slugify(title)}"
    preview = c.get("preview_text") or preview_text
    write_issue(slug, title, date, body, number=number, preview=preview, force=args.force)
    print(f"imported Relay campaign {c['id']} as _issues/{slug}.html")
    print(f"COVERAGE row: | {number or ''} | {date} | Relay campaign {c['id']} | yes |")
    if failed:
        print(f"warning: {len(failed)} image(s) could not be downloaded", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--number", type=int, help="weekly issue number to import")
    g.add_argument("--latest", action="store_true", help="import the newest sent weekly issue")
    g.add_argument("--campaign-id", type=int, help="import one campaign by id")
    ap.add_argument("--scan", type=int, default=1000,
                    help="how many of the most recent campaigns to scan (default 1000)")
    ap.add_argument("--date", help="send date override (YYYY-MM-DD) for headerless campaigns")
    ap.add_argument("--title", help="subject override for headerless campaigns")
    ap.add_argument("--url", default=os.environ.get("RELAY_URL", "https://relay.datatalks.club"))
    ap.add_argument("--api-key", default=os.environ.get("RELAY_API_KEY"))
    ap.add_argument("--force", action="store_true", help="overwrite an existing issue")
    args = ap.parse_args()
    if not args.api_key:
        ap.error("missing Relay admin API key (--api-key or RELAY_API_KEY)")

    if args.campaign_id:
        c = api(args.url, args.api_key, f"/api/admin/campaigns/{args.campaign_id}")
        number, date = header_of(c.get("html_body") or "")
        if date is None and not args.date:
            ap.error(f"campaign {args.campaign_id} has no #N date header; pass --date (and --title)")
        return import_campaign(c, number, date, args)

    found, scanned = search_recent(args.url, args.api_key, args.scan)
    if args.latest:
        if not found:
            ap.error(f"no sent weekly issue found in the {scanned} scanned campaigns")
        c, n, date = max(found, key=lambda t: t[1])
        if not args.force and (Path("_issues") / f"weekly-{n}.html").exists():
            print(f"weekly-{n} already archived; nothing new to import")
            return
        return import_campaign(c, n, date, args)

    found, scanned = search_recent(args.url, args.api_key, args.scan, args.number)
    if not found:
        ap.error(f"no sent campaign found carrying #{args.number} in the {scanned} scanned campaigns")
    c, n, date = found[0]
    return import_campaign(c, n, date, args)


if __name__ == "__main__":
    main()
