#!/usr/bin/env python3
"""Add one issue to the archive after it has been sent.

    python3 tools/add_issue.py --number 302 --date 2026-11-09 \\
        --title "Subject line of the issue" --html path/to/sent.html

--html is the HTML exactly as sent (use - for stdin). The script strips
preheader junk, unsubscribe/preferences/forward links, merge tags and tracking
pixels, downloads the images into images/, and writes _issues/<slug>.html.
Then rebuild the site (rustkyll build) and open a PR; merging to main
publishes the site.

Use --kind standalone (no --number) for sponsor stand-alones; the slug is then
<date>-<slugified title>. Existing slugs are refused unless --force is given.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive import local_links, slugify, write_issue  # noqa: E402
from clean import clean  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--html", required=True, help="path to the sent HTML, or - for stdin")
    ap.add_argument("--title", required=True, help="subject line")
    ap.add_argument("--date", required=True, help="send date, YYYY-MM-DD")
    ap.add_argument("--number", type=int, help="issue number (weekly issues)")
    ap.add_argument("--kind", choices=["weekly", "standalone", "other"])
    ap.add_argument("--source", help="original public URL, if any")
    ap.add_argument("--force", action="store_true", help="overwrite an existing issue")
    a = ap.parse_args()

    import re
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", a.date):
        ap.error("--date must be YYYY-MM-DD")
    slug = f"weekly-{a.number}" if a.number else f"{a.date}-{slugify(a.title)}"
    html = sys.stdin.read() if a.html == "-" else Path(a.html).read_text()
    body, preview, failed = clean(html, local_links(), all_hosts=True)
    write_issue(slug, a.title, a.date, body, number=a.number,
                preview=preview, source=a.source, force=a.force)
    print(f"wrote _issues/{slug}.html")
    for u in failed:
        print("warning: image not downloaded:", u, file=sys.stderr)


if __name__ == "__main__":
    main()
