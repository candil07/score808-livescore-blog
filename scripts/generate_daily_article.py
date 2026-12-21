#!/usr/bin/env python3
"""
Generate one daily football fixtures article for GitHub Pages (Jekyll).

Data source: the same match API used by the main Score808 site
(api.colatv88xd.cc). Override with the MATCH_API_URL environment
variable; the URL may contain {date}, replaced with the WIB date
(YYYY-MM-DD).

Examples:
    python scripts/generate_daily_article.py
    python scripts/generate_daily_article.py --date 2026-12-22
    python scripts/generate_daily_article.py --sample scripts/sample_matches.json

Principles:
- Only facts from the data (teams, competition, kick-off, status, score).
  No invented statistics, injuries or head-to-head records.
- If the API fails or returns no matches: exit 1 and publish nothing,
  so the GitHub Actions run visibly fails and can be re-run manually.
- If the article for that date already exists, it is updated in place.
- Each fixture links to its full match centre on the main site.
"""

import argparse
import json
import os
import re
import sys
import urllib.request
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path

WIB = timezone(timedelta(hours=7), name="WIB")
MAIN_SITE = "https://tigoals.candil.eu.org"
MATCH_CENTRE = MAIN_SITE + "/p/matchday.html?match={match_id}"
LIVESCORE_BOARD = "https://candil07.github.io/score808-livescore-blog/"
DEFAULT_API = "https://api.colatv88xd.cc/api/matches?date={date}"
MAX_MATCHES = 80

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

# Competitions shown first and used as "featured matches"
PRIORITY = [
    "indonesia", "liga 1", "premier league", "champions league",
    "la liga", "serie a", "bundesliga", "ligue 1", "europa league",
    "fa cup", "copa del rey", "eredivisie", "saudi",
]

INTRO_TEMPLATES = [
    (
        "There are {total} football matches scheduled for {date}. "
        "This article lists the full fixture schedule in Western "
        "Indonesia Time (WIB, UTC+7), including {leagues}, plus the "
        "featured matches most worth watching today."
    ),
    (
        "Football fans can look forward to {total} matches on {date}. "
        "Below is the complete schedule in WIB (UTC+7) from competitions "
        "such as {leagues}, with kick-off times and match status."
    ),
    (
        "Today's football fixtures for {date} feature {total} matches "
        "across competitions including {leagues}. Check the full list "
        "below so you do not miss your team's kick-off."
    ),
]


def date_label(dt):
    return f"{DAYS[dt.weekday()]}, {dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def parse_time(value):
    """matchTime from the API may be seconds, milliseconds or ISO text."""
    if value in (None, ""):
        return None
    try:
        ts = float(value)
        if ts < 100_000_000_000:  # seconds -> milliseconds
            ts *= 1000
        return datetime.fromtimestamp(ts / 1000, tz=timezone.utc).astimezone(WIB)
    except (TypeError, ValueError, OSError):
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(WIB)
        except ValueError:
            return None


def score_value(value):
    if isinstance(value, list):
        return value[0] if value else ""
    return "" if value is None else value


def status_label(match):
    text = str(match.get("match_status") or "").lower()
    code = match.get("matchStatus")
    try:
        code = int(code)
    except (TypeError, ValueError):
        code = None
    if code == 4 or "half" in text or text == "ht":
        return "HT"
    if "live" in text or match.get("liveStatus") == 2 or code == 2:
        return "LIVE"
    if code in (3, 8, 9) or re.search(r"finished|complete|ended|full.?time|^ft$", text):
        return "FT"
    return "Upcoming"


def priority(league):
    name = league.lower()
    for i, key in enumerate(PRIORITY):
        if key in name:
            return i
    return len(PRIORITY)


def clean(text):
    return str(text or "").replace("|", "-").strip()


def kickoff_label(match, dt):
    """Kick-off time in WIB; add the date for next-day (early morning) games."""
    ko = match["kickoff"]
    if not ko:
        return "--:--"
    label = ko.strftime("%H:%M")
    if ko.date() != dt.date():
        label += f" ({ko.day} {MONTHS[ko.month - 1][:3]})"
    return label


def yaml_str(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def fetch_matches(date_str, sample_path=None):
    if sample_path:
        data = json.loads(Path(sample_path).read_text(encoding="utf-8"))
    else:
        url = os.environ.get("MATCH_API_URL") or DEFAULT_API
        url = url.replace("{date}", date_str)
        req = urllib.request.Request(
            url, headers={"User-Agent": "Score808LivescoreBlog/1.0"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))

    raw = data.get("data") if isinstance(data, dict) else None
    if isinstance(raw, dict):
        items = list(raw.values())
    elif isinstance(raw, list):
        items = raw
    elif isinstance(data, list):
        items = data
    else:
        items = []

    matches = []
    for m in items:
        if not isinstance(m, dict):
            continue
        # The API also carries basketball (sportId 2) etc. Football only.
        sport = m.get("sportId", m.get("sport_id"))
        if sport is not None and str(sport) != "1":
            continue
        # Main team/competition names may be Vietnamese; English versions
        # live under node_api_data when present. Prefer those.
        node = m.get("node_api_data") or {}
        home = clean(
            (node.get("home_team") or {}).get("name")
            or m.get("homeTeamName") or m.get("home_name")
        )
        away = clean(
            (node.get("away_team") or {}).get("name")
            or m.get("awayTeamName") or m.get("away_name")
        )
        if not home or not away:
            continue
        kickoff = parse_time(m.get("matchTime") or m.get("match_time"))
        league = clean(
            (node.get("competition") or {}).get("name")
            or m.get("competitionName") or m.get("competition_name")
        )
        matches.append(
            {
                "id": str(m.get("matchId") or m.get("match_id") or ""),
                "league": league or "Football",
                "home": home,
                "away": away,
                "kickoff": kickoff,
                "status": status_label(m),
                "home_score": score_value(m.get("homeScore")),
                "away_score": score_value(m.get("awayScore")),
            }
        )
    matches.sort(
        key=lambda x: (
            priority(x["league"]),
            x["kickoff"] or datetime.max.replace(tzinfo=WIB),
            x["league"],
        )
    )
    return matches[:MAX_MATCHES]


def build_article(matches, dt):
    date = date_label(dt)
    groups = OrderedDict()
    for m in matches:
        groups.setdefault(m["league"], []).append(m)
    leagues = list(groups.keys())
    league_phrase = ", ".join(leagues[:4])
    if len(leagues) > 4:
        league_phrase += ", and other competitions"

    featured = [m for m in matches if priority(m["league"]) < len(PRIORITY)][:5] or matches[:5]
    top = featured[0]
    title = (
        f"Football Fixtures Today, {date}: "
        f"{top['home']} vs {top['away']} and {len(matches) - 1} More Matches"
    )
    description = (
        f"Today's football fixtures for {date} with kick-off times in WIB, "
        f"including {top['home']} vs {top['away']} and matches from "
        f"leagues around the world."
    )
    if len(description) > 160:
        description = description[:157].rsplit(" ", 1)[0] + "..."

    intro = INTRO_TEMPLATES[dt.timetuple().tm_yday % len(INTRO_TEMPLATES)].format(
        total=len(matches), date=date, leagues=league_phrase
    )

    lines = [
        "---",
        f"title: {yaml_str(title)}",
        f"description: {yaml_str(description)}",
        f"date: {dt.strftime('%Y-%m-%d')} 06:00:00 +0700",
        "categories: [Fixtures]",
        "tags: [" + ", ".join(yaml_str(x) for x in leagues[:6]) + "]",
        "---",
        "",
        intro,
        "",
        f"To follow scores as they happen, open the "
        f"[Score808 Livescore board]({LIVESCORE_BOARD}), which updates "
        f"automatically every 30 seconds.",
        "",
        "## Featured Matches Today",
        "",
    ]
    for m in featured:
        jam = kickoff_label(m, dt)
        centre = (
            f" [Match Centre]({MATCH_CENTRE.format(match_id=m['id'])})"
            if m["id"] else ""
        )
        lines.append(
            f"- **{m['home']} vs {m['away']}** — {m['league']}, "
            f"kick-off {jam} WIB.{centre}"
        )
    lines += [
        "",
        "The matches above are selected from the competitions followed "
        "most closely by our readers. Fixtures can change by decision of "
        "the organiser, so please double-check kick-off times before "
        "the match.",
        "",
        "## Full Fixture Schedule",
        "",
    ]
    for league, items in groups.items():
        lines += [f"### {league}", "",
                  "| Kick-off (WIB) | Match | Score / Status | Info |",
                  "|---|---|---|---|"]
        for m in sorted(items, key=lambda x: x["kickoff"] or datetime.max.replace(tzinfo=WIB)):
            jam = kickoff_label(m, dt)
            if m["status"] in ("LIVE", "HT", "FT") and m["home_score"] != "" and m["away_score"] != "":
                skor = f"{m['home_score']} - {m['away_score']} ({m['status']})"
            else:
                skor = m["status"]
            centre = (
                f"[Match Centre]({MATCH_CENTRE.format(match_id=m['id'])})"
                if m["id"] else "-"
            )
            lines.append(f"| {jam} | {m['home']} vs {m['away']} | {skor} | {centre} |")
        lines.append("")

    lines += [
        "## How to Follow Live Scores",
        "",
        f"While matches are in play, live scores and LIVE, HT and FT "
        f"status are available on the [Score808 Livescore board]"
        f"({LIVESCORE_BOARD}) with team and competition logos and a live "
        f"match tracker. Complete information for each fixture is on "
        f"the [main Score808 site]({MAIN_SITE}).",
        "",
        "## Frequently Asked Questions",
        "",
        f"### Which matches are played on {date}?",
        "",
        f"There are {len(matches)} scheduled matches, including "
        f"{top['home']} vs {top['away']} in the {top['league']}, plus "
        f"fixtures from {league_phrase}. The full list is in the "
        f"schedule above.",
        "",
        "### What time do today's matches kick off?",
        "",
        "All times in this article use Western Indonesia Time (WIB, "
        "UTC+7). Today's featured match kicks off at "
        + kickoff_label(top, dt)
        + f" WIB ({top['home']} vs {top['away']}). The live board shows "
        "kick-off times in your local timezone.",
        "",
        "### Where can I see live scores and final results?",
        "",
        f"Live scores, results and the match tracker are on the "
        f"[Score808 Livescore board]({LIVESCORE_BOARD}); full match "
        f"information is available via each fixture's Match Centre link.",
        "",
    ]
    return title, "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="Article date YYYY-MM-DD (default: today WIB)")
    parser.add_argument("--sample", help="Use a sample JSON file instead of the API")
    parser.add_argument("--out-dir", default="_posts", help="Output folder (default _posts)")
    args = parser.parse_args()

    if args.date:
        dt = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=WIB)
    else:
        dt = datetime.now(WIB)
    date_str = dt.strftime("%Y-%m-%d")

    try:
        matches = fetch_matches(date_str, args.sample)
    except Exception as exc:  # API down / format changed
        print(f"ERROR: failed to fetch match data: {exc}", file=sys.stderr)
        return 1

    if not matches:
        print(f"ERROR: no matches for {date_str}; article not published.",
              file=sys.stderr)
        return 1

    title, content = build_article(matches, dt)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{date_str}-football-fixtures-today.md"
    path.write_text(content, encoding="utf-8")
    print(f"OK: {path} ({len(matches)} matches) - {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
