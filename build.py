#!/usr/bin/env python3
"""
Catholic News Digest — static site builder.

Reads feeds.txt, fetches each RSS feed, merges the items, and writes
a single page to site/index.html. Designed to run on a schedule via
GitHub Actions and be hosted on GitHub Pages.

Only dependency: feedparser  (pip install feedparser)
"""

import datetime as dt
import html
import re
import sys
from pathlib import Path

import feedparser

# ----------------------------------------------------------------------
# Settings — edit these to taste
# ----------------------------------------------------------------------
SITE_TITLE = "Catholic News Digest"
TAGLINE = "A daily roundup of headlines from Catholic outlets. All links go to the original source."
MAX_PER_SOURCE = 8          # keep any one outlet from flooding the page
MAX_TOTAL = 60              # total items shown
SNIPPET_CHARS = 220         # length of the one-line summary
FEEDS_FILE = "feeds.txt"
OUTPUT_DIR = "site"

# ----------------------------------------------------------------------
# Liturgical season (approximate, general Roman calendar)
# ----------------------------------------------------------------------
SEASON_COLORS = {
    "Ordinary Time": "#3E6B4F",   # green
    "Advent":        "#5C4482",   # violet
    "Christmas":     "#A8842C",   # gold (stands in for white)
    "Lent":          "#5C4482",   # violet
    "Easter":        "#A8842C",   # gold (stands in for white)
    "Pentecost":     "#9C2B23",   # red
}


def easter_date(year: int) -> dt.date:
    """Anonymous Gregorian computus."""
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
    """Return (season name, hex color). Approximate but calendar-aware."""
    year = today.year
    easter = easter_date(year)
    ash_wednesday = easter - dt.timedelta(days=46)
    pentecost = easter + dt.timedelta(days=49)

    # Advent: starts the 4th Sunday before Christmas
    christmas = dt.date(year, 12, 25)
    advent_start = christmas - dt.timedelta(days=(christmas.weekday() + 1) % 7 + 21)
    # Christmas season runs through the Baptism of the Lord (approx. Sunday after Jan 6)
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
# Feed fetching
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
    items, seen_titles = [], set()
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
                if key in seen_titles:
                    continue
                seen_titles.add(key)
                published = e.get("published_parsed") or e.get("updated_parsed")
                when = (
                    dt.datetime(*published[:6], tzinfo=dt.timezone.utc)
                    if published else None
                )
                items.append({
                    "source": name,
                    "title": title,
                    "link": link,
                    "snippet": clean_text(e.get("summary", ""), SNIPPET_CHARS),
                    "when": when,
                })
                count += 1
            print(f"  \u2713 {name}: {count} items")
        except Exception as exc:  # one bad feed never kills the build
            print(f"  ! {name}: {exc}", file=sys.stderr)

    epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    items.sort(key=lambda x: x["when"] or epoch, reverse=True)
    return items[:MAX_TOTAL]


# ----------------------------------------------------------------------
# Page rendering
# ----------------------------------------------------------------------
def render(items: list[dict], today: dt.date) -> str:
    season, accent = liturgical_season(today)
    date_str = today.strftime("%A, %B %-d, %Y") if sys.platform != "win32" else today.strftime("%A, %B %d, %Y")

    rows = []
    for it in items:
        when = it["when"].strftime("%b %-d") if it["when"] else ""
        meta = f'{html.escape(it["source"])}' + (f' &middot; {when}' if when else "")
        snippet = f'<p class="snippet">{html.escape(it["snippet"])}</p>' if it["snippet"] else ""
        rows.append(f"""
      <article class="item">
        <p class="eyebrow">{meta}</p>
        <h2><a href="{html.escape(it["link"], quote=True)}" rel="noopener">{html.escape(it["title"])}</a></h2>
        {snippet}
      </article>""")

    body = "\n".join(rows) if rows else '<p class="empty">No articles could be fetched. Check feeds.txt and try again.</p>'
    built = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(SITE_TITLE)}</title>
<meta name="description" content="{html.escape(TAGLINE)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600&family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root {{
    --paper: #FBFAF6;
    --ink: #22201B;
    --muted: #7A7468;
    --hairline: #E6E2D8;
    --season: {accent};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font-family: "Inter", system-ui, sans-serif;
    line-height: 1.55;
  }}
  .band {{ height: 4px; background: var(--season); }}
  main {{ max-width: 44rem; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; }}
  header.masthead {{ text-align: center; margin-bottom: 2.75rem; }}
  .cross {{ color: var(--season); font-size: 1.1rem; letter-spacing: .5em; }}
  h1 {{
    font-family: "Cormorant Garamond", serif;
    font-weight: 600;
    font-size: clamp(2.1rem, 6vw, 3rem);
    margin: .35rem 0 .4rem;
    letter-spacing: .01em;
  }}
  .dateline {{
    font-size: .78rem;
    text-transform: uppercase;
    letter-spacing: .14em;
    color: var(--muted);
  }}
  .dateline .season {{ color: var(--season); font-weight: 500; }}
  .tagline {{ font-size: .9rem; color: var(--muted); margin-top: .9rem; }}
  .item {{ padding: 1.4rem 0; border-top: 1px solid var(--hairline); }}
  .item:first-of-type {{ border-top: 2px solid var(--ink); }}
  .eyebrow {{
    margin: 0 0 .3rem;
    font-size: .72rem;
    text-transform: uppercase;
    letter-spacing: .12em;
    color: var(--season);
    font-weight: 500;
  }}
  .item h2 {{
    margin: 0;
    font-family: "Source Serif 4", Georgia, serif;
    font-weight: 600;
    font-size: 1.22rem;
    line-height: 1.3;
  }}
  .item h2 a {{ color: inherit; text-decoration: none; }}
  .item h2 a:hover, .item h2 a:focus-visible {{ text-decoration: underline; text-decoration-color: var(--season); text-underline-offset: 3px; }}
  a:focus-visible {{ outline: 2px solid var(--season); outline-offset: 2px; }}
  .snippet {{ margin: .45rem 0 0; font-size: .92rem; color: var(--muted); }}
  footer {{
    margin-top: 3rem;
    padding-top: 1.25rem;
    border-top: 1px solid var(--hairline);
    font-size: .78rem;
    color: var(--muted);
    text-align: center;
  }}
  .empty {{ color: var(--muted); font-style: italic; }}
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
{body}
  <footer>
    <p>Headlines and excerpts belong to their publishers; every link opens the original article at its source.</p>
    <p>Updated {built}.</p>
  </footer>
</main>
</body>
</html>
"""


def main() -> None:
    today = dt.datetime.now(dt.timezone.utc).date()
    print(f"Building {SITE_TITLE} for {today} \u2014 fetching feeds:")
    feeds = load_feeds(FEEDS_FILE)
    items = fetch_items(feeds)
    out = Path(OUTPUT_DIR)
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(render(items, today), encoding="utf-8")
    print(f"Wrote {out / 'index.html'} with {len(items)} items.")


if __name__ == "__main__":
    main()
