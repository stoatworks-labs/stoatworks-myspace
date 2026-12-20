#!/usr/bin/env python3
"""Bring stoatspace's numbers and blog up to date with stoatworks-labs.com.

The page is static and hand-made, but a few parts of it only restate the real site:
the project and board counts, and the "Latest Blog Entries" box. Those parts are
marked in site/index.html and rewritten here from what the real site publishes:

  * <span data-auto="projects|boards|others">N</span>
        projects and boards from the home page's own stats ("Public projects 256",
        "Open boards 5"); others = projects - 8, for the Top 8 line.
  * the <ul class="blog"> list after the "auto:blog" comment
        the newest release days from /releases.xml, each line in scene-speak built
        from the project's one-line hook in /catalog.json.

Everything else (Top 8, comments, blurbs, mood) stays hand-curated.

Standard library only, so the scheduled workflow needs no install step. Writes the
file only when something changed, and prints what. Exits non-zero, writing nothing,
if the site can't be read or no longer looks the way this expects: a refresh that
quietly blanks the blog would be worse than a red run.

  python3 tools/refresh.py            # update site/index.html in place
  python3 tools/refresh.py --check    # exit 1 if an update is due, change nothing
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

SITE = "https://stoatworks-labs.com"
PAGE = Path(__file__).resolve().parent.parent / "site" / "index.html"
BLOG_LINES = 5
UA = "stoatspace-refresh/1 (+https://github.com/stoatworks-labs/stoatworks-myspace)"


def fetch(path: str) -> bytes:
    req = urllib.request.Request(SITE + path, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status != 200:
            raise SystemExit(f"{path}: HTTP {r.status}")
        return r.read()


# ───────────── counts ─────────────

def counts(home: str) -> dict[str, int]:
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", home, flags=re.S)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))
    found = {}
    for key, label in (("projects", "Public projects"), ("boards", "Open boards")):
        m = re.search(re.escape(label) + r" (\d+)", text)
        if not m:
            raise SystemExit(f'home page no longer shows "{label} N"; update tools/refresh.py')
        found[key] = int(m.group(1))
    if not 50 <= found["projects"] <= 5000 or not 1 <= found["boards"] <= 500:
        raise SystemExit(f"implausible counts {found}; refusing to write them")
    found["others"] = found["projects"] - 8
    return found


# ───────────── scene-speak ─────────────

WORDS = {
    "you": "u", "your": "ur", "you're": "ur", "to": "2", "too": "2", "for": "4",
    "and": "&", "before": "b4", "are": "r", "see": "c", "one": "1", "love": "♥",
    "with": "w/", "people": "ppl", "someone": "some1", "anyone": "any1",
    "great": "gr8", "later": "l8r", "thanks": "thx", "please": "pls",
}
TAILS = [" ♥", " xD", "!!! ♥", " :3", " omg", " rawr", "!!!", " &lt;3", " ^_^", " xoxo"]
NEW_OPENERS = ["NEW!!! ", "omg new friend: ", "say hi 2 ", "brand new: "]


def scene(text: str) -> str:
    def swap(m: re.Match) -> str:
        w = m.group(0)
        out = WORDS.get(w.lower())
        if out is None:
            return w
        return out.upper() if w.isupper() and len(w) > 1 else out
    text = re.sub(r"[A-Za-z']+", swap, text.rstrip("."))
    return text[:1].lower() + text[1:]


def pick(options: list[str], seed: str) -> str:
    """Stable choice, so an unchanged feed gives an unchanged page (no churn commits)."""
    return options[int(hashlib.sha1(seed.encode()).hexdigest(), 16) % len(options)]


# ───────────── blog ─────────────

def releases(feed: bytes) -> list[dict]:
    items = []
    for it in ET.fromstring(feed).iter("item"):
        title, link, date = it.findtext("title"), it.findtext("link"), it.findtext("pubDate")
        if not (title and link and date):
            continue
        m = re.search(r"/software/([^/]+)/?$", link)
        items.append({
            "title": title.strip(),
            "link": link.strip(),
            "slug": m.group(1) if m else None,
            "day": parsedate_to_datetime(date).date(),
        })
    if not items:
        raise SystemExit("releases.xml has no items; refusing to blank the blog")
    return items


def blog(items: list[dict], hooks: dict[str, str]) -> str:
    days: dict = {}
    for it in items:
        days.setdefault(it["day"], []).append(it)

    lines = []
    for day in sorted(days, reverse=True):
        group = days[day]
        # A first release is the news; a day of 30 point releases is one line, not 30.
        group.sort(key=lambda i: not re.search(r"v0\.1\.0$|v1\.0\.0$", i["title"]))
        shown = group if len(group) <= 2 else group[:1]
        for it in shown:
            if len(lines) == BLOG_LINES:
                break
            hook = hooks.get(it["slug"] or "", "")
            is_new = bool(re.search(r"v0\.1\.0$", it["title"]))
            text = (pick(NEW_OPENERS, it["title"]) if is_new else "") + html.escape(it["title"], quote=False)
            if hook:
                text += ": " + html.escape(scene(hook), quote=False)
            text += pick(TAILS, it["title"] + str(day))
            if len(group) > 2:
                text += f" (+ {len(group) - 1} more releases that day?!?!)"
            lines.append(
                f'        <li><a href="{html.escape(it["link"])}">{text}</a> '
                f'<span>({day.strftime("%d/%m/%Y")})</span></li>'
            )
        if len(lines) == BLOG_LINES:
            break
    return "\n".join(lines)


# ───────────── put it together ─────────────

def render(page: str, nums: dict[str, int], blog_html: str) -> str:
    for key, n in nums.items():
        page, hits = re.subn(
            rf'(<span\b[^>]*\bdata-auto="{key}"[^>]*>)[^<]*(</span>)', rf"\g<1>{n}\g<2>", page
        )
        if key != "others" and hits == 0:
            raise SystemExit(f'no data-auto="{key}" in index.html')
    m = re.search(r'(<ul class="blog">\n\s*<!-- auto:blog[^\n]*-->\n)(.*?)(\n\s*</ul>)', page, re.S)
    if not m:
        raise SystemExit("index.html has lost its auto:blog marker")
    return page[: m.start(2)] + blog_html + page[m.end(2):]


def main() -> int:
    check = "--check" in sys.argv[1:]
    home = fetch("/").decode("utf-8", "replace")
    catalog = json.loads(fetch("/catalog.json"))
    hooks = {e["slug"]: e.get("hook") or "" for e in catalog.get("entries", []) if e.get("slug")}
    items = releases(fetch("/releases.xml"))

    old = PAGE.read_text(encoding="utf-8")
    new = render(old, counts(home), blog(items, hooks))
    if new == old:
        print("stoatspace is up to date")
        return 0
    if check:
        print("stoatspace is behind stoatworks-labs.com")
        return 1
    PAGE.write_text(new, encoding="utf-8")
    print(f"updated {PAGE.relative_to(PAGE.parent.parent)} ({datetime.now():%Y-%m-%d %H:%M})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
