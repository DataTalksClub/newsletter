"""Shared writer for rustkyll archive inputs: ``_issues/<slug>.html`` + images.

Front matter carries everything the ``issue`` layout needs; the email body
follows it untouched (no ``{{``/``{%`` sequences exist in cleaned content,
so Liquid passes it through). ``sort_key`` pins the exact archive order
(date, then issue number, then slug), which the index and the pager rely on.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISSUES = ROOT / "_issues"


def yq(value):
    """Double-quoted YAML scalar on one line."""
    s = re.sub(r"\s+", " ", str(value)).strip()
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def slugify(text, limit=60):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit].strip("-") or "issue"


def sort_key(date, number, slug):
    return f"{date}-{(number or 0):09d}-{slug}"


def front_matter(path):
    """Front matter of an ``_issues/*.html`` file as a dict of raw strings."""
    fm = {}
    with path.open(encoding="utf-8") as fh:
        assert fh.readline().strip() == "---"
        for line in fh:
            line = line.rstrip("\n")
            if line.strip() == "---":
                break
            key, _, value = line.partition(":")
            fm[key.strip()] = value.strip().strip('"')
    return fm


def local_links():
    """Archived public URLs (mailchi.mp, campaign-archive, ...) -> local page."""
    links = {}
    for f in ISSUES.glob("*.html"):
        source = front_matter(f).get("source")
        if source:
            key = re.sub(r"^https?://", "", source).split("?")[0].rstrip("/")
            links[key] = f"/issues/{f.stem}/"
    return links


def write_issue(slug, title, date, body, number=None, preview="", source=None, force=False):
    """Write ``_issues/<slug>.html``; return its path. Refuses clobbering."""
    ISSUES.mkdir(exist_ok=True)
    path = ISSUES / f"{slug}.html"
    if path.exists() and not force:
        raise FileExistsError(f"{path} exists; pass --force to overwrite")
    fm = ["---", "layout: issue", f"title: {yq(title)}",
          f"sort_key: {sort_key(date, number, slug)}"]
    if number:
        fm.append(f"number: {number}")
    fm.append(f"date: {date}")
    if preview:
        fm.append(f"preview: {yq(preview)}")
    if source:
        fm.append(f"source: {yq(source)}")
    fm.append(f"description: {yq(preview or 'Archived issue of the DataTalks.Club Weekly newsletter.')}")
    fm.append("---")
    path.write_text("\n".join(fm) + "\n" + body, encoding="utf-8")
    return path
