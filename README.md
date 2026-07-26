# Catholic News Digest

A self-updating Catholic news page. A small Python script fetches RSS feeds
from Catholic outlets, merges the headlines, and generates one clean HTML
page. GitHub Actions rebuilds it every morning and GitHub Pages hosts it —
no server, no database, no cost.

A small touch: the site's accent color follows the liturgical calendar —
green in Ordinary Time, violet in Advent and Lent, gold in the Christmas
and Easter seasons, red on Pentecost. It's computed automatically each day.

## Setup (about 10 minutes, one time)

1. **Create a free GitHub account** at github.com if you don't have one.

2. **Create a new repository.** Click the "+" (top right) → "New repository."
   Name it anything (e.g. `catholic-news`), set it to **Public**
   (required for free GitHub Pages), and click "Create repository."

3. **Upload these files.** On the new repo page, click
   "uploading an existing file" and drag in everything from this folder —
   `build.py`, `feeds.txt`, `README.md`, and the `.github` folder with the
   workflow inside it. Commit the upload.

   *Note:* if your uploader flattens folders, you can instead create the
   workflow file by hand: "Add file" → "Create new file," type
   `.github/workflows/build.yml` as the name (the slashes create the
   folders), and paste in the contents of build.yml.

4. **Turn on GitHub Pages.** In the repo: Settings → Pages →
   under "Build and deployment," set **Source** to **GitHub Actions**.

5. **Run it once.** Go to the Actions tab → "Build and deploy site" →
   "Run workflow." In about a minute your site is live at
   `https://YOURUSERNAME.github.io/catholic-news/`

From then on it rebuilds itself every morning at 6:00 AM Eastern.

## Everyday changes

- **Add or remove a source:** edit `feeds.txt` (one line per feed), commit,
  done. The site rebuilds automatically on every edit.
- **Rename the site or change limits:** the settings are the constants at
  the top of `build.py` (`SITE_TITLE`, `MAX_PER_SOURCE`, `MAX_TOTAL`, etc.).
- **Change the schedule:** edit the `cron:` line in
  `.github/workflows/build.yml`. Times are UTC.
- **Custom domain** (optional, ~$12/yr): buy a domain, then
  Settings → Pages → Custom domain, and follow GitHub's DNS instructions.

## If a feed stops working

The build never fails because of one bad feed — it just skips it and notes
it in the Actions log. To check: Actions tab → latest run → "Build the
page" step. If a source shows `!`, its feed URL has moved; find the new one
(most sites list feeds at `/feed`, `/rss`, or a page called "RSS Feeds")
and update `feeds.txt`.

## A note on copyright

This page shows headlines and short excerpts only, with every link going
to the publisher's own site — the accepted use of public RSS feeds. Don't
modify it to republish full article text without permission from the outlet.
