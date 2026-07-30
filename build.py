#!/usr/bin/env python3
"""
Catholic Daily — static site builder.

Builds one page with three parts, all rendered at build time into
site/index.html:

  1. Today's Gospel — citation from the Catholic Readings API, with the
     full passage embedded from a bundled public-domain Douay-Rheims text.
  2. A short daily reflection, if one is written in reflections.json.
  3. A Catholic news roundup (the 12 newest items) from the feeds in
     feeds.txt.

Designed to run on a schedule via GitHub Actions and deploy the site/
folder to GitHub Pages.

Dependencies: feedparser  (pip install feedparser)
Everything else uses the Python standard library.
"""

import datetime as dt
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

import feedparser

# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------
SITE_TITLE = "Catholic Daily"
TAGLINE = "Today's Gospel and a roundup of Catholic headlines, every morning."
MAX_PER_SOURCE = 6
MAX_TOTAL = 12              # newest headlines shown
SNIPPET_CHARS = 160
FEEDS_FILE = "feeds.txt"
GOSPELS_FILE = "douay-rheims-gospels.json"
REFLECTIONS_FILE = "reflections.json"
OUTPUT_DIR = "site"

# ----------------------------------------------------------------------
# Liturgical season (approximate, general Roman calendar)
# ----------------------------------------------------------------------
SEASON_COLORS = {
    "Ordinary Time": "#3E6B4F",
    "Advent":        "#5C4482",
    "Christmas":     "#A8842C",
    "Lent":          "#5C4482",
    "Easter":        "#A8842C",
    "Pentecost":     "#9C2B23",
}


def easter_date(year: int) -> dt.date:
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def liturgical_season(today: dt.date) -> tuple[str, str]:
    year = today.year
    easter = easter_date(year)
    ash_wednesday = easter - dt.timedelta(days=46)
    pentecost = easter + dt.timedelta(days=49)
    christmas = dt.date(year, 12, 25)
    advent_start = christmas - dt.timedelta(days=(christmas.weekday() + 1) % 7 + 21)
    jan6 = dt.date(year, 1, 6)
    baptism = jan6 + dt.timedelta(days=(6 - jan6.weekday()) % 7 or 7)

    if today >= advent_start and today < christmas:
        season = "Advent"
    elif today >= christmas or today <= baptism:
        season = "Christmas"
    elif ash_wednesday <= today < easter:
        season = "Lent"
    elif easter <= today < pentecost:
        season = "Easter"
    elif today == pentecost:
        season = "Pentecost"
    else:
        season = "Ordinary Time"
    return season, SEASON_COLORS[season]


# ----------------------------------------------------------------------
# Gospel: citation from API + text from bundled Douay-Rheims
# ----------------------------------------------------------------------
BOOKS = {
    "matthew": "Matthew", "mt": "Matthew",
    "mark": "Mark", "mk": "Mark",
    "luke": "Luke", "lk": "Luke",
    "john": "John", "jn": "John",
}


def fetch_readings(today: dt.date) -> dict:
    """Get today's readings (citations) from the Catholic Readings API."""
    url = (
        "https://cpbjr.github.io/catholic-readings-api/readings/"
        f"{today:%Y}/{today:%m-%d}.json"
    )
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        print(f"  \u2713 readings API: {data.get('readings', {}).get('gospel', '?')}")
        return data
    except Exception as exc:
        print(f"  ! readings API failed: {exc}", file=sys.stderr)
        return {}


def parse_citation(cit: str):
    """Turn 'Matthew 13:24-30, 36-43' into structured chapter/verse spans."""
    c = re.sub(r"^(Saint|St\.?)\s+", "", str(cit)).strip()
    m = re.match(r"^([A-Za-z]+)\.?\s+(.+)$", c)
    if not m:
        return None
    book = BOOKS.get(m.group(1).lower())
    if not book:
        return None
    segs, cur_ch = [], None
    for part in m.group(2).split(","):
        part = re.sub(r"[\u2013\u2014]", "-", part.strip())
        part = re.sub(r"(\d)[a-c]\b", r"\1", part)   # drop 12a -> 12
        mm = re.match(r"^(\d+):(\d+)\s*-\s*(\d+):(\d+)$", part)
        if mm:
            segs.append((int(mm[1]), int(mm[2]), int(mm[3]), int(mm[4]))); cur_ch = int(mm[3]); continue
        mm = re.match(r"^(\d+):(\d+)\s*-\s*(\d+)$", part)
        if mm:
            segs.append((int(mm[1]), int(mm[2]), int(mm[1]), int(mm[3]))); cur_ch = int(mm[1]); continue
        mm = re.match(r"^(\d+):(\d+)$", part)
        if mm:
            segs.append((int(mm[1]), int(mm[2]), int(mm[1]), int(mm[2]))); cur_ch = int(mm[1]); continue
        mm = re.match(r"^(\d+)\s*-\s*(\d+)$", part)
        if mm and cur_ch:
            segs.append((cur_ch, int(mm[1]), cur_ch, int(mm[2]))); continue
        mm = re.match(r"^(\d+)$", part)
        if mm and cur_ch:
            segs.append((cur_ch, int(mm[1]), cur_ch, int(mm[1]))); continue
        return None
    return (book, segs)


def gospel_verses(citation: str, bible: dict):
    """Return list of (verse_num, text) for the citation, or None."""
    parsed = parse_citation(citation)
    if not parsed:
        return None
    book, segs = parsed
    book_data = bible.get(book)
    if not book_data:
        return None
    out = []
    for fc, fv, tc, tv in segs:
        for ch in range(fc, tc + 1):
            ch_data = book_data.get(str(ch))
            if not ch_data:
                return None
            max_v = max(int(v) for v in ch_data)
            start = fv if ch == fc else 1
            end = min(tv, max_v) if ch == tc else max_v
            for v in range(start, end + 1):
                text = ch_data.get(str(v))
                if text:
                    out.append((v, text))
    return out or None


def load_json(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"  ! could not read {path}: {exc}", file=sys.stderr)
        return {}


# ----------------------------------------------------------------------
# Feeds
# ----------------------------------------------------------------------
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def clean_text(raw: str, limit: int) -> str:
    text = html.unescape(TAG_RE.sub(" ", raw or ""))
    text = WS_RE.sub(" ", text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "\u2026"
    return text


def load_feeds(path: str) -> list[tuple[str, str]]:
    feeds = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, url = line.partition("|")
        feeds.append((name.strip(), url.strip()))
    return feeds


def fetch_items(feeds: list[tuple[str, str]]) -> list[dict]:
    items, seen = [], set()
    for name, url in feeds:
        try:
            parsed = feedparser.parse(url)
            if parsed.bozo and not parsed.entries:
                print(f"  ! {name}: could not parse feed ({url})", file=sys.stderr)
                continue
            count = 0
            for e in parsed.entries:
                if count >= MAX_PER_SOURCE:
                    break
                title = clean_text(e.get("title", ""), 200)
                link = e.get("link", "")
                if not title or not link:
                    continue
                key = title.lower()
                if key in seen:
                    continue
                seen.add(key)
                published = e.get("published_parsed") or e.get("updated_parsed")
                when = dt.datetime(*published[:6], tzinfo=dt.timezone.utc) if published else None
                items.append({
                    "source": name, "title": title, "link": link,
                    "snippet": clean_text(e.get("summary", ""), SNIPPET_CHARS),
                    "when": when,
                })
                count += 1
            print(f"  \u2713 {name}: {count} items")
        except Exception as exc:
            print(f"  ! {name}: {exc}", file=sys.stderr)

    epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    items.sort(key=lambda x: x["when"] or epoch, reverse=True)
    return items[:MAX_TOTAL]


# ----------------------------------------------------------------------
# Rendering
# ----------------------------------------------------------------------
def render_gospel(readings: dict, bible: dict, today: dt.date) -> str:
    r = readings.get("readings", {})
    gospel_cit = r.get("gospel", "")
    usccb = readings.get("usccbLink") or f"https://bible.usccb.org/bible/readings/{today:%m%d%y}.cfm"

    if not gospel_cit:
        return (
            '<div class="status">Today\u2019s reading list couldn\u2019t be loaded. '
            f'Read the full readings at <a href="{html.escape(usccb)}" rel="noopener">USCCB</a>.</div>'
        )

    verses = gospel_verses(gospel_cit, bible)
    verses_html = ""
    if verses:
        spans = "".join(
            f'<span class="vnum">{v}</span>{html.escape(t)} ' for v, t in verses
        )
        verses_html = (
            f'<div class="verses">{spans}</div>'
            '<p class="trans-note">Douay\u2011Rheims translation (public domain). '
            'The translation proclaimed at Mass may differ slightly.</p>'
        )

    other = []
    for label, key in (("First Reading", "firstReading"),
                       ("Psalm", "psalm"),
                       ("Second Reading", "secondReading")):
        if r.get(key):
            other.append(
                f'<div class="row"><dt>{label}</dt><dd>{html.escape(r[key])}</dd></div>'
            )
    other_html = f'<dl class="other">{"".join(other)}</dl>' if other else ""

    return f"""<div class="gospel-card">
      <div class="label">Gospel</div>
      <div class="citation">{html.escape(gospel_cit)}</div>
      {verses_html}
      <a class="read" href="{html.escape(usccb)}" rel="noopener">Read at USCCB (NAB translation)</a>
    </div>{other_html}"""


def render_reflection(reflections: dict, today: dt.date) -> str:
    text = reflections.get(f"{today:%Y-%m-%d}")
    if not text:
        return ""
    paras = "".join(
        f"<p>{html.escape(p.strip())}</p>"
        for p in re.split(r"\n\s*\n", str(text)) if p.strip()
    )
    return f'<div class="reflection"><div class="label">Reflection</div>{paras}</div>'


def render_news(items: list[dict]) -> str:
    if not items:
        return '<p class="empty">No headlines could be fetched on the last build.</p>'
    rows = []
    for it in items:
        when = it["when"].strftime("%b %-d") if it["when"] else ""
        meta = html.escape(it["source"]) + (f" &middot; {when}" if when else "")
        snippet = f'<p class="snippet">{html.escape(it["snippet"])}</p>' if it["snippet"] else ""
        rows.append(f"""<article class="item">
        <p class="eyebrow">{meta}</p>
        <h3><a href="{html.escape(it["link"], quote=True)}" rel="noopener">{html.escape(it["title"])}</a></h3>
        {snippet}
      </article>""")
    return "\n".join(rows)


def render(readings, bible, reflections, items, today) -> str:
    season, accent = liturgical_season(today)
    date_str = today.strftime("%A, %B %-d, %Y") if sys.platform != "win32" else today.strftime("%A, %B %d, %Y")
    built = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    gospel_html = render_gospel(readings, bible, today)
    reflection_html = render_reflection(reflections, today)
    news_html = render_news(items)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(SITE_TITLE)}</title>
<meta name="description" content="{html.escape(TAGLINE)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {{
    --paper: #FBFAF6;
    --paper-dim: #F2F0E8;
    --ink: #22201B;
    --muted: #7A7468;
    --hairline: #E6E2D8;
    --season: {accent};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--paper); color: var(--ink);
    font-family: "Inter", system-ui, sans-serif; line-height: 1.55;
  }}
  .band {{ height: 4px; background: var(--season); }}
  main {{ max-width: 44rem; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; }}
  header.masthead {{ text-align: center; margin-bottom: 1rem; }}
  .cross {{ color: var(--season); font-size: 1.1rem; letter-spacing: .5em; }}
  h1 {{
    font-family: "Cormorant Garamond", serif; font-weight: 600;
    font-size: clamp(2.3rem, 6vw, 3.2rem); margin: .35rem 0 .4rem; letter-spacing: .01em;
  }}
  .dateline {{
    font-size: .78rem; text-transform: uppercase; letter-spacing: .14em; color: var(--muted);
  }}
  .dateline .season {{ color: var(--season); font-weight: 500; }}
  .tagline {{ font-size: .9rem; color: var(--muted); margin-top: .9rem; }}

  /* Equal-weight section headers */
  .section-head {{
    border-top: 3px double var(--hairline);
    padding-top: 1.4rem; margin: 2.5rem 0 1.1rem;
  }}
  .section-head h2 {{
    font-family: "Cormorant Garamond", serif; font-weight: 600;
    font-size: clamp(1.5rem, 4vw, 1.9rem); margin: 0; line-height: 1.15;
  }}
  .section-sub {{ font-size: .8rem; color: var(--muted); margin: .15rem 0 0; }}

  /* Gospel */
  .gospel-card {{
    border: 1px solid var(--hairline); border-left: 4px solid var(--season);
    padding: 1.5rem 1.6rem 1.4rem; margin-bottom: 1.1rem;
  }}
  .gospel-card .label, .reflection .label {{
    font-size: .72rem; letter-spacing: .12em; text-transform: uppercase;
    color: var(--muted); margin-bottom: .5rem;
  }}
  .gospel-card .citation {{
    font-family: "Cormorant Garamond", serif; font-weight: 600;
    font-size: clamp(1.6rem, 4.5vw, 2.1rem); line-height: 1.2; margin-bottom: .8rem;
  }}
  .verses {{
    font-family: "Source Serif 4", Georgia, serif; font-size: 1.08rem;
    line-height: 1.7; margin: .2rem 0 .8rem;
  }}
  .verses .vnum {{
    font-family: "Inter", sans-serif; font-size: .68rem; font-weight: 600;
    color: var(--season); vertical-align: super; margin: 0 .18rem 0 .42rem;
  }}
  .verses .vnum:first-child {{ margin-left: 0; }}
  .trans-note {{ font-size: .75rem; color: var(--muted); margin: 0 0 .9rem; }}
  .gospel-card a.read {{
    display: inline-block; font-size: .82rem; font-weight: 600; color: #fff;
    background: var(--season); padding: .55rem 1rem; border-radius: 3px; text-decoration: none;
  }}
  .gospel-card a.read:hover {{ opacity: .9; }}
  dl.other {{ border-top: 1px solid var(--hairline); margin: 0 0 .5rem; }}
  dl.other .row {{
    display: flex; gap: 1rem; padding: .7rem .1rem;
    border-bottom: 1px solid var(--hairline); font-size: .9rem;
  }}
  dl.other dt {{ flex: 0 0 8rem; color: var(--muted); }}
  dl.other dd {{ font-family: "Source Serif 4", Georgia, serif; font-weight: 600; margin: 0; }}

  /* Reflection */
  .reflection {{
    background: var(--paper-dim); border: 1px solid var(--hairline);
    padding: 1.5rem 1.6rem; margin-top: 1.2rem;
  }}
  .reflection p {{
    font-family: "Source Serif 4", Georgia, serif; font-size: 1.05rem; line-height: 1.65; margin: 0;
  }}
  .reflection p + p {{ margin-top: .7rem; }}

  /* News */
  .item {{ padding: 1.3rem 0; border-top: 1px solid var(--hairline); }}
  .item:first-of-type {{ border-top: 2px solid var(--ink); }}
  .eyebrow {{
    margin: 0 0 .3rem; font-size: .72rem; text-transform: uppercase;
    letter-spacing: .12em; color: var(--season); font-weight: 500;
  }}
  .item h3 {{
    margin: 0; font-family: "Source Serif 4", Georgia, serif;
    font-weight: 600; font-size: 1.18rem; line-height: 1.3;
  }}
  .item h3 a {{ color: inherit; text-decoration: none; }}
  .item h3 a:hover, .item h3 a:focus-visible {{
    text-decoration: underline; text-decoration-color: var(--season); text-underline-offset: 3px;
  }}
  a:focus-visible {{ outline: 2px solid var(--season); outline-offset: 2px; }}
  .snippet {{ margin: .45rem 0 0; font-size: .9rem; color: var(--muted); }}
  .status, .empty {{ color: var(--muted); font-style: italic; }}
  .status {{
    font-style: normal; background: var(--paper-dim);
    border: 1px solid var(--hairline); padding: 1rem 1.2rem; font-size: .95rem;
  }}
  .status a {{ color: var(--season); font-weight: 600; }}
  footer {{
    margin-top: 3rem; padding-top: 1.25rem; border-top: 1px solid var(--hairline);
    font-size: .78rem; color: var(--muted); text-align: center;
  }}
</style>
</head>
<body>
<div class="band"></div>
<main>
  <header class="masthead">
    <div class="cross" aria-hidden="true">&#10016;</div>
    <h1>{html.escape(SITE_TITLE)}</h1>
    <p class="dateline"><span class="season">{season}</span> &nbsp;&middot;&nbsp; {date_str}</p>
    <p class="tagline">{html.escape(TAGLINE)}</p>
  </header>

  <section>
    <div class="section-head">
      <h2>Today&rsquo;s Gospel</h2>
      <p class="section-sub">{season}</p>
    </div>
    {gospel_html}
    {reflection_html}
  </section>

  <section>
    <div class="section-head">
      <h2>Catholic News Roundup</h2>
      <p class="section-sub">Updated {built} &middot; headlines link to the original source</p>
    </div>
    {news_html}
  </section>

  <footer>
    <p>Headlines and excerpts belong to their publishers; every link opens the original article at its source.</p>
    <p>Gospel citations from the Catholic Readings API; full text in the public-domain Douay&#8209;Rheims. Updated {built}.</p>
  </footer>
</main>
</body>
</html>
"""


def main() -> None:
    today = dt.datetime.now(dt.timezone.utc).date()
    print(f"Building {SITE_TITLE} for {today}:")
    readings = fetch_readings(today)
    bible = load_json(GOSPELS_FILE)
    reflections = load_json(REFLECTIONS_FILE)
    feeds = load_feeds(FEEDS_FILE)
    items = fetch_items(feeds)

    out = Path(OUTPUT_DIR)
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(
        render(readings, bible, reflections, items, today), encoding="utf-8"
    )
    print(f"Wrote {out / 'index.html'} \u2014 gospel: "
          f"{'yes' if readings.get('readings', {}).get('gospel') else 'NO'}, "
          f"reflection: {'yes' if reflections.get(f'{today:%Y-%m-%d}') else 'no'}, "
          f"{len(items)} headlines.")


if __name__ == "__main__":
    main()
