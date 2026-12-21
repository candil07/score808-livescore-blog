# Score808 Livescore — GitHub Pages

Live football scores site for [tigoals.candil.eu.org](https://tigoals.candil.eu.org),
built with Jekyll (GitHub Pages) and GitHub Actions.
Live at https://candil07.github.io/score808-livescore-blog/

## How it works

- **Live scores board** (`index.html` + `assets/js/livescore.js`):
  loads today's football matches from
  `https://api.colatv88xd.cc/api/matches?date=YYYY-MM-DD`, shows team
  and competition logos, live/upcoming/finished filters, search and
  date navigation, and auto-refreshes every 30 seconds.
- **Live match tracker**: an embedded
  `widgets-livetracker.nami.com` iframe. The tracker id is taken from
  each match's `animationUrl`; tapping **Tracker** on a match loads it
  into the iframe.
- **Match Centre**: every match links to
  `https://tigoals.candil.eu.org/p/matchday.html?match={matchId}` for
  complete match information.
- **Daily article**: every day at 06:00 WIB, GitHub Actions runs
  `scripts/generate_daily_article.py`, which publishes one English
  "Football Fixtures Today" article to `_posts/` and commits it.
  GitHub Pages rebuilds automatically. Articles contain only facts
  from the data; if the API fails, the workflow fails visibly and
  publishes nothing.

## Configuration

- `_config.yml` — site title, `url`/`baseurl` for GitHub Pages.
- `MATCH_API_URL` repository variable (Settings → Secrets and
  variables → Actions → Variables) overrides the article API URL;
  `{date}` is replaced with the WIB date.
- Workflow permissions must be **Read and write** (Settings → Actions
  → General) so the daily article can be committed.
