# Catholic Daily — Gospel & News

A one-page site: today's Gospel reading at the top, a Catholic news roundup below.

- **Gospel section** runs entirely in the visitor's browser — it pulls today's
  citation and feast day from the free Catholic Readings API, then displays the full
  Gospel passage in the public-domain Douay-Rheims translation (bundled with the
  site), with a link to USCCB for the NAB text read at Mass. Nothing to maintain.
- **News section** is rebuilt every morning by GitHub Actions: `build_news.py` fetches
  the RSS feeds listed at the top of that file, merges the 12 newest headlines, and
  regenerates `index.html`.

## Files

| File | What it does |
|---|---|
| `template.html` | The page design; `<!--NEWS-->` marks where headlines go |
| `build_news.py` | Fetches feeds, fills the template, writes `index.html` |
| `douay-rheims-gospels.json` | Full text of the four Gospels (Douay-Rheims, public domain) |
| `reflections.json` | Your daily reflections, keyed by date (`"YYYY-MM-DD": "text"`) |
| `index.html` | The generated page GitHub Pages serves (auto-updated) |
| `.github/workflows/build.yml` | Schedules the daily rebuild at 5 AM Eastern |

## Setup (one time, ~10 minutes)

1. Create a free account at github.com if you don't have one.
2. Click **+ → New repository**. Name it anything (e.g. `catholic-daily`), keep it
   **Public**, and create it.
3. Click **uploading an existing file** and drag in everything from this folder —
   including the `.github` folder. Commit.
   - If your computer hides the `.github` folder or the web upload skips it, create
     the file by hand: **Add file → Create new file**, type
     `.github/workflows/build.yml` as the name, and paste in the contents.
4. Go to **Settings → Pages**. Under *Build and deployment*, set Source to
   **Deploy from a branch**, branch **main**, folder **/ (root)**. Save.
5. Go to the **Actions** tab. If prompted, enable workflows. Then open
   "Build daily news page" and click **Run workflow** to do the first news build.
6. In a minute or two your site is live at
   `https://YOUR-USERNAME.github.io/catholic-daily/`

From then on it updates itself every morning. To change sources, edit the `FEEDS`
list at the top of `build_news.py` right in the GitHub web editor — saving the edit
triggers a rebuild automatically.

## Writing daily reflections

Open `reflections.json` in the GitHub web editor (pencil icon), add an entry for any
date, and commit:

```json
{
  "2026-07-28": "Today's reflection text...",
  "2026-07-29": "Tomorrow's reflection text..."
}
```

The page shows the entry matching the visitor's date, styled in a quiet block under
the Gospel text. Days with no entry simply show no reflection — nothing breaks. You
can write ahead in batches; keep entries separated by commas, with each date in
quotes. Blank lines inside a reflection (written as `\n\n`) become paragraph breaks.

## Notes

- Check the first Action run's log: each feed prints `ok` with an entry count. If one
  shows 0 entries, its feed URL may have changed — swap in the outlet's current RSS
  address.
- The page shows headline + short snippet + link out, which is the standard
  respectful way to aggregate; full articles stay on the publishers' sites.
- A custom domain (e.g. from Porkbun, ~$12/yr) can be pointed at the site later
  under **Settings → Pages → Custom domain**.
