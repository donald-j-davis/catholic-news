"""Build index.html: merge Catholic news RSS feeds into the site template.

Runs daily via GitHub Actions (see .github/workflows/build.yml).
Edit the FEEDS list to add or remove sources.
"""

import html
import re
import time
from datetime import datetime, timezone

import feedparser

# ---------------------------------------------------------------- settings

FEEDS = [
    ("Vatican News", "https://www.vaticannews.va/en.rss.xml"),
    ("Catholic News Agency", "https://www.catholicnewsagency.com/rss/news.xml"),
    ("National Catholic Register", "https://www.ncregister.com/rss"),
    ("The Pillar", "https://www.pillarcatholic.com/feed"),
    ("Crux", "https://cruxnow.com/feed"),
]

MAX_PER_SOURCE = 6      # keep any one outlet from dominating
MAX_TOTAL = 12          # total headlines on the page
SNIPPET_CHARS = 150     # headline + short snippet + link only

TEMPLATE = "template.html"
OUTPUT = "index.html"

# ---------------------------------------------------------------- helpers


def clean_snippet(raw: str) -> str:
    """Strip HTML tags and trim to a short teaser."""
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > SNIPPET_CHARS:
        text = text[:SNIPPET_CHARS].rsplit(" ", 1)[0] + "…"
    return text


def entry_time(entry) -> float:
    for key in ("published_parsed", "updated_parsed"):
        val = entry.get(key)
        if val:
            return time.mktime(val)
    return 0.0


def when_label(ts: float) -> str:
    if not ts:
        return ""
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
    if hours < 1:
        return "just now"
    if hours < 24:
        return f"{int(hours)}h ago"
    days = int(hours // 24)
    return f"{days}d ago" if days < 7 else dt.strftime("%b %-d")


# ---------------------------------------------------------------- build

items = []
for source, url in FEEDS:
    try:
        feed = feedparser.parse(url)
        for entry in feed.entries[:MAX_PER_SOURCE]:
            title = (entry.get("title") or "").strip()
            link = (entry.get("link") or "").strip()
            if not title or not link:
                continue
            items.append({
                "source": source,
                "title": title,
                "link": link,
                "snippet": clean_snippet(entry.get("summary", "")),
                "ts": entry_time(entry),
            })
        print(f"ok   {source}: {len(feed.entries)} entries")
    except Exception as exc:  # a dead feed shouldn't kill the build
        print(f"skip {source}: {exc}")

items.sort(key=lambda x: x["ts"], reverse=True)
items = items[:MAX_TOTAL]

blocks = []
for it in items:
    when = when_label(it["ts"])
    when_html = f' <span class="when">· {html.escape(when)}</span>' if when else ""
    snippet_html = f'<p>{html.escape(it["snippet"])}</p>' if it["snippet"] else ""
    blocks.append(
        f'''<article class="news-item">
  <div class="source">{html.escape(it["source"])}{when_html}</div>
  <h3><a href="{html.escape(it["link"])}" rel="noopener">{html.escape(it["title"])}</a></h3>
  {snippet_html}
</article>'''
    )

news_html = "\n".join(blocks) if blocks else (
    '<p class="status">No headlines loaded on the last build — '
    'they will return on the next scheduled run.</p>'
)

with open(TEMPLATE, encoding="utf-8") as f:
    page = f.read()

build_date = datetime.now(timezone.utc).strftime("%B %d, %Y %H:%M UTC")
page = page.replace("<!--NEWS-->", news_html)
page = page.replace("<!--BUILD_DATE-->", build_date)

with open(OUTPUT, "w", encoding="utf-8") as f:
    f.write(page)

print(f"wrote {OUTPUT} with {len(items)} headlines")
