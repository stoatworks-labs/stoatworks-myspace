#!/usr/bin/env python3
"""Bring stoatspace up to date with stoatworks-labs.com.

The page is hand-made, but these parts of it only restate the real site, so they are
marked in site/index.html and rewritten here from what the real site publishes
(the home page's stats, /catalog.json and /releases.xml):

  * <span data-auto="projects|boards|others">N</span>
        projects and boards from the home page's own stats ("Public projects 256",
        "Open boards 5"); others = projects - 8, for the Top 8 line.
  * the blog list after the "auto:blog" comment
        the newest release days, each line in scene-speak built from the project's
        one-line hook in catalog.json.
  * the Top 8 after the "auto:top8" comment
        the eight newest projects: the ones whose first release in the feed is latest.
  * the comments after the "auto:comments" comment
        one comment from each of the twelve most recently released projects.

Avatars for the Top 8 and comments are the site's own /thumbs/<slug>.png, cropped to
the right-hand side (the cards are a title panel on the left and the screenshot on the
right, so a centre crop cuts the name in half) and saved as 200px JPEGs in
site/img/top8/. They are fetched once and kept, and pruned when nothing uses them any
more. The page's CSP allows images from its own origin only, which is why they are
copied rather than linked.

  * the mood between the "auto:mood" comments
        from the date and the latest releases: a release-day frenzy beats the season
        (December, Halloween, Valentine's, New Year), which beats whatever shipped
        most recently, which beats the old default when nothing has for a while.

The blurbs, interests and the rest stay hand-made.

Needs Pillow for the avatars (pip install pillow); everything else is the standard
library. Writes only when something changed. Exits non-zero, writing nothing, if the
site can't be read or no longer looks the way this expects: a refresh that quietly
blanks the page would be worse than a red run.

  python3 tools/refresh.py            # update site/ in place
  python3 tools/refresh.py --check    # exit 1 if an update is due, change nothing
"""

from __future__ import annotations

import hashlib
import html
import io
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

SITE = "https://stoatworks-labs.com"
ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "site" / "index.html"
AVATARS = ROOT / "site" / "img" / "top8"
BLOG_LINES = 5
TOP = 8
COMMENTS = 12
PER_DAY = 3
UA = "stoatspace-refresh/2 (+https://github.com/stoatworks-labs/stoatworks-myspace)"


def fetch(path: str) -> bytes:
    req = urllib.request.Request(SITE + path, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status != 200:
            raise SystemExit(f"{path}: HTTP {r.status}")
        return r.read()


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def attr(s: str) -> str:
    return html.escape(s, quote=True)


def pick(options: list[str], seed: str) -> str:
    """Stable choice, so an unchanged feed gives an unchanged page (no churn commits)."""
    return options[int(hashlib.sha1(seed.encode()).hexdigest(), 16) % len(options)]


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
    found["others"] = found["projects"] - TOP
    return found


# ───────────── scene-speak ─────────────

WORDS = {
    "you": "u", "your": "ur", "you're": "ur", "to": "2", "too": "2", "for": "4",
    "and": "&", "before": "b4", "are": "r", "see": "c", "one": "1", "love": "♥",
    "with": "w/", "people": "ppl", "someone": "some1", "anyone": "any1",
    "great": "gr8", "later": "l8r", "thanks": "thx", "please": "pls",
}
TAILS = [" ♥", " xD", "!!! ♥", " :3", " omg", " rawr", "!!!", " <3", " ^_^", " xoxo"]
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


# ───────────── the feed ─────────────

def releases(feed: bytes) -> list[dict]:
    """Feed items, newest first, as the feed orders them."""
    items = []
    for it in ET.fromstring(feed).iter("item"):
        title, link, when = it.findtext("title"), it.findtext("link"), it.findtext("pubDate")
        if not (title and link and when):
            continue
        m = re.search(r"/software/([^/]+)/?$", link)
        v = re.search(r"\bv(\d[\w.\-]*)$", title.strip())
        items.append({
            "title": title.strip(),
            "link": link.strip(),
            "slug": m.group(1) if m else None,
            "version": "v" + v.group(1) if v else "",
            "day": parsedate_to_datetime(when).date(),
        })
    if not items:
        raise SystemExit("releases.xml has no items; refusing to blank the page")
    return items


def is_first(it: dict) -> bool:
    return it["version"] in ("v0.1.0", "v1.0.0")


# ───────────── blog ─────────────

def blog(items: list[dict], cat: dict[str, dict]) -> str:
    days: dict[date, list] = {}
    for it in items:
        days.setdefault(it["day"], []).append(it)

    lines = []
    for day in sorted(days, reverse=True):
        group = sorted(days[day], key=lambda i: not is_first(i))  # a first release is the news
        shown = group if len(group) <= 2 else group[:1]
        for it in shown:
            if len(lines) == BLOG_LINES:
                break
            hook = cat.get(it["slug"] or "", {}).get("hook") or ""
            new = it["version"] == "v0.1.0"
            text = (pick(NEW_OPENERS, it["title"]) if new else "") + esc(it["title"])
            if hook:
                text += ": " + esc(scene(hook))
            text += esc(pick(TAILS, it["title"] + str(day)))
            if len(group) > 2:
                text += f" (+ {len(group) - 1} more releases that day?!?!)"
            lines.append(
                f'        <li><a href="{attr(it["link"])}">{text}</a> '
                f'<span>({day.strftime("%d/%m/%Y")})</span></li>'
            )
        if len(lines) == BLOG_LINES:
            break
    return "\n".join(lines)


# ───────────── Top 8 ─────────────

def top8(items: list[dict], cat: dict[str, dict]) -> list[dict]:
    """The newest friends: the latest first releases (v0.1.0 / v1.0.0) in the feed.

    Not "first appearance in the feed": the feed only holds the last couple of hundred
    releases, so an old plugin's point release looks brand new by that test. If there
    are ever fewer than eight first releases in the feed, the latest releases top it up.
    """
    usable = [it for it in items if it["slug"] in cat and cat[it["slug"]].get("thumb")]
    out: list[dict] = []
    for it in [i for i in usable if is_first(i)] + usable:
        if it["slug"] not in {f["slug"] for f in out}:
            out.append({"slug": it["slug"], "link": it["link"]})
        if len(out) == TOP:
            return out
    raise SystemExit(f"only {len(out)} projects with thumbnails in the feed")


def top8_html(friends: list[dict], cat: dict[str, dict]) -> str:
    out = []
    for f in friends:
        e = cat[f["slug"]]
        out.append(
            f'        <li><a href="{attr(f["link"])}" title="{attr(e.get("hook") or e["name"])}">'
            f'<span class="top8__name">{esc(e["name"])}</span>'
            f'<img src="img/top8/{f["slug"]}.jpg" alt="" width="100" height="100" loading="lazy"></a></li>'
        )
    return "\n".join(out)


# ───────────── comments ─────────────

NEW_LINES = [
    "thx 4 the add!!! i'm new here, be nice :3",
    "omg hiii!!! just got here. {hook} ♥",
    "PC4PC? (plugin 4 plugin) i'm new!!! xD",
    "new friend alert!!! {hook}, that's me ♥",
    "hiiii i'm {name}!!! {hook}. pls add me back xoxo",
]
UPDATE_LINES = [
    "just updated 2 {version}!!! still ur bff ♥",
    "{version} is out & i'm feeling SO much better now xD",
    "new version who dis? ({version}) ♥",
    "thx 4 the update!!! {version} 4eva",
    "got a glow-up 2day ({version}) rate me 1-10 xD",
    "{version}!!! fixed some bugs, made some new ones jk ♥",
    "it's me, {name} {version}. same me, fewer bugs :3",
]
FLAVOUR = {
    "plugin": ["(add me 2 ur Resolume deck pls)", "(i live on ur GPU now, hope that's ok)",
               "(put me on a layer & never take me off)"],
    "app": ["(i'm in ur Applications folder ;) )", "(run me at 2am, that's when i'm best)"],
    "web": ["(no install, i'm just a tab lol)", "(bookmark me or i'll cry)"],
    "companion": ["(press my buttons ;) )", "(i'm on ur Stream Deck, page 1, top left)"],
    "firmware": ["(flash me ♥)", "(don't unplug me mid-update!!!)"],
    "addin": ["(i'm in ur PowerPoint now)", "(next slide pls)"],
}
THANKS = "~ThAnKs FoR tHe AdD~"


def minute(seed: str) -> int:
    return int(hashlib.sha1(seed.encode()).hexdigest(), 16) % (24 * 60)


def stamp(day: date, seed: str) -> str:
    h, m = divmod(minute(seed), 60)
    return f"{day:%b} {day.day} {day.year} {h % 12 or 12}:{m:02d} {'PM' if h >= 12 else 'AM'}"


def comments(items: list[dict], cat: dict[str, dict]) -> list[dict]:
    """The latest releases, at most PER_DAY from any one day so a day of thirty point
    releases doesn't fill the whole wall; a day's first releases get in first."""
    days: dict[date, list] = {}
    for it in items:
        if it["slug"] in cat and cat[it["slug"]].get("thumb"):
            days.setdefault(it["day"], []).append(it)
    seen, out = set(), []
    for day in sorted(days, reverse=True):
        taken = []
        for it in sorted(days[day], key=lambda i: not is_first(i)):
            if it["slug"] not in seen and len(taken) < PER_DAY:
                seen.add(it["slug"])
                taken.append(it)
        # newest first within the day too, by the made-up time on each comment
        taken.sort(key=lambda i: minute(i["slug"] + i["version"]), reverse=True)
        out += taken
        if len(out) >= COMMENTS:
            return out[:COMMENTS]
    return out


def comments_html(picked: list[dict], cat: dict[str, dict]) -> str:
    out = []
    for it in picked:
        e, s = cat[it["slug"]], it["slug"]
        seed = s + it["version"]
        hook = scene(e.get("hook") or "").rstrip("!.")
        fields = {"name": e["name"], "version": it["version"] or "a new version", "hook": hook}
        lines = NEW_LINES if is_first(it) else UPDATE_LINES
        if not hook:
            lines = [l for l in lines if "{hook}" not in l] or UPDATE_LINES
        body = ""
        if is_first(it) and pick(["y", "n"], seed) == "y":
            body += f'<p class="thanks glitter">{THANKS}</p>'
        body += "<p>" + esc(pick(lines, seed).format(**fields))
        flavour = FLAVOUR.get(e.get("kind") or "")
        if flavour:
            body += f'<br><span class="dim">{esc(pick(flavour, seed + "f"))}</span>'
        body += "</p>"
        out.append(
            '        <li class="c">\n'
            f'          <a class="c__who" href="{attr(it["link"])}"><img src="img/top8/{s}.jpg" '
            f'alt="" width="64" height="64" loading="lazy">{esc(e["name"])}</a>\n'
            f'          <div class="c__body"><p class="c__date">{stamp(it["day"], seed)}</p>{body}</div>\n'
            "        </li>"
        )
    return "\n".join(out)


# ───────────── avatars ─────────────

def avatar(slug: str, thumb: str) -> bytes:
    from PIL import Image  # only needed when a new face turns up

    img = Image.open(io.BytesIO(fetch(thumb))).convert("RGB")
    w, h = img.size
    # The same crop as the hand-made ones (sips -c 590 590 --cropOffset 65 690 on a
    # 1280x720 card), scaled to whatever size the card actually is.
    side = round(590 * h / 720)
    left, top = w - side, round(65 * h / 720)
    img = img.crop((left, top, left + side, top + side)).resize((200, 200), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80, optimize=True)
    return buf.getvalue()


# ───────────── mood ─────────────

FRENZY = 10   # releases in one day that make it a frenzy, whatever the season
KIND_MOODS = {
    "plugin": ["shader-y", "rendering", "GPU-warm"],
    "app": ["compiling", "notarising", "code-signed &amp; proud"],
    "web": ["deploying", "refreshing", "cache-busted"],
    "companion": ["button-happy", "pressing all the buttons"],
    "firmware": ["flashing", "bootloading"],
    "addin": ["presenting", "on the next slide"],
}


def proj_link(slug: str, cat: dict[str, dict], text: str | None = None) -> str:
    e = cat.get(slug)
    if not e:
        return esc(text or slug)
    return f'<a href="{SITE}/software/{slug}/">{esc(text or e["name"])}</a>'


def mood(items: list[dict], cat: dict[str, dict], today: date) -> str:
    latest = items[0]["day"]
    on_latest = [i for i in items if i["day"] == latest]
    ago = (today - latest).days

    if ago == 0 and len(on_latest) >= FRENZY:
        return f"release-day frenzy!!! xD ({len(on_latest)} releases 2day)"

    md = (today.month, today.day)
    if (12, 31) <= md or md <= (1, 1):
        return "new year, new firmware :3"
    if md == (2, 14):
        return "in ♥ w/ phantom power"
    if (10, 20) <= md <= (10, 31):
        return "spooky :3 " + (f"(carving a {proj_link('pumpkin', cat)})" if "pumpkin" in cat else "(boo)")
    if (12, 1) <= md <= (12, 26):
        return "festive :3 " + (f"(wrapped in {proj_link('tinsel', cat)})" if "tinsel" in cat else "(tinsel everywhere)")

    it = next((i for i in items if i["slug"] in cat), items[0])
    name = proj_link(it["slug"], cat, it["title"]) if it["slug"] in cat else esc(it["title"])
    if ago <= 1:
        word = pick(KIND_MOODS.get(cat.get(it["slug"], {}).get("kind") or "", ["excited"]), it["title"])
        return f"{word} :3 ({name} just dropped)"
    if ago <= 6:
        return f"proud :3 ({name}, {ago} days ago)"
    if ago <= 30:
        return "soldering :3"
    return "sleepy... zzz (it's been a while, i'm prob on a gig)"


# ───────────── put it together ─────────────

def splice(page: str, marker: str, tag_open: str, body: str) -> str:
    m = re.search(
        rf"({re.escape(tag_open)}\n\s*<!-- auto:{marker}\b[^\n]*-->\n)(.*?)(\n\s*</(?:ul|ol)>)", page, re.S
    )
    if not m:
        raise SystemExit(f"index.html has lost its auto:{marker} marker")
    return page[: m.start(2)] + body + page[m.end(2):]


def render(page: str, nums: dict[str, int], parts: dict[str, str]) -> str:
    for key, n in nums.items():
        page, hits = re.subn(
            rf'(<span\b[^>]*\bdata-auto="{key}"[^>]*>)[^<]*(</span>)', rf"\g<1>{n}\g<2>", page
        )
        if hits == 0:
            raise SystemExit(f'no data-auto="{key}" in index.html')
    page = splice(page, "blog", '<ul class="blog">', parts["blog"])
    page = splice(page, "top8", '<ul class="top8">', parts["top8"])
    page = splice(page, "comments", '<ol class="comments" data-comments>', parts["comments"])
    page, hits = re.subn(r"(<!-- auto:mood -->).*?(<!-- /auto:mood -->)",
                         lambda m: m.group(1) + parts["mood"] + m.group(2), page, flags=re.S)
    if hits != 1:
        raise SystemExit("index.html has lost its auto:mood markers")
    return page


def main() -> int:
    check = "--check" in sys.argv[1:]
    home = fetch("/").decode("utf-8", "replace")
    catalog = json.loads(fetch("/catalog.json"))
    cat = {e["slug"]: e for e in catalog.get("entries", []) if e.get("slug") and e.get("name")}
    if len(cat) < 50:
        raise SystemExit(f"catalog.json has only {len(cat)} entries; refusing")
    items = releases(fetch("/releases.xml"))

    friends = top8(items, cat)
    picked = comments(items, cat)
    parts = {
        "blog": blog(items, cat),
        "top8": top8_html(friends, cat),
        "comments": comments_html(picked, cat),
        "mood": mood(items, cat, datetime.now(timezone.utc).date()),
    }

    old = PAGE.read_text(encoding="utf-8")
    new = render(old, counts(home), parts)

    wanted = {f["slug"] for f in friends} | {c["slug"] for c in picked}
    missing = sorted(s for s in wanted if not (AVATARS / f"{s}.jpg").exists())
    unused = sorted(p for p in AVATARS.glob("*.jpg") if f"img/top8/{p.name}" not in new)

    if new == old and not missing and not unused:
        print("stoatspace is up to date")
        return 0
    if check:
        print("stoatspace is behind stoatworks-labs.com")
        return 1

    # Make every avatar before touching the page, so a failed fetch leaves no broken image.
    AVATARS.mkdir(parents=True, exist_ok=True)
    made = {s: avatar(s, cat[s]["thumb"]) for s in missing}
    for s, data in made.items():
        (AVATARS / f"{s}.jpg").write_bytes(data)
        print(f"new avatar: {s}")
    if new != old:
        PAGE.write_text(new, encoding="utf-8")
        print("updated site/index.html")
    for p in unused:
        p.unlink()
        print(f"pruned avatar: {p.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
