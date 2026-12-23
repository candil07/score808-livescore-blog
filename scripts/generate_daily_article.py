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
LIVESCORE_BOARD = "https://livescore.candil.eu.org/"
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
                "home_logo": (node.get("home_team") or {}).get("logo") or m.get("homeTeamLogo") or "",
                "away_logo": (node.get("away_team") or {}).get("logo") or m.get("awayTeamLogo") or "",
                "league_logo": (node.get("competition") or {}).get("logo") or m.get("competitionLogo") or "",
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


def build_article(matches, dt, image_rel=None):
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
    short_date = dt.strftime("%d %b %Y")
    title = f"Football Fixtures Today ({short_date}): {top['home']} vs {top['away']}"
    seo_home = top["home"].removeprefix("CLB ")
    seo_away = top["away"].removeprefix("CLB ")
    seo_title = f"Football Fixtures Today ({dt.strftime('%d %b')}): {seo_home} vs {seo_away}"
    if len(seo_title) > 60:
        seo_title = f"Football Fixtures Today ({dt.strftime('%d %b %Y')}) | Tigoals"
    description = (
        f"Football fixtures for {date} with kick-off times in WIB, "
        f"including {top['home']} vs {top['away']} and matches from "
        f"leagues around the world."
    )
    if len(description) > 155:
        description = description[:152].rsplit(" ", 1)[0] + "..."

    intro = INTRO_TEMPLATES[dt.timetuple().tm_yday % len(INTRO_TEMPLATES)].format(
        total=len(matches), date=date, leagues=league_phrase
    )

    lines = [
        "---",
        f"title: {yaml_str(title)}",
        f"seo_title: {yaml_str(seo_title)}",
        f"description: {yaml_str(description)}",
        f"date: {dt.strftime('%Y-%m-%d')} 06:00:00 +0700",
        "categories: [Fixtures]",
        "tags: [" + ", ".join(yaml_str(x) for x in leagues[:6]) + "]",
    ]
    image_alt = (
        f"{top['home']} vs {top['away']} - {top['league']} team logos, "
        f"Tigoals Livescore football fixtures {date}"
    )
    if image_rel:
        lines += [
            f"image: {yaml_str('/' + image_rel)}",
            f"image_alt: {yaml_str(image_alt)}",
        ]
    lines += ["---", ""]
    lines += [
        intro,
        "",
        f"To follow scores as they happen, open the "
        f"[Tigoals Livescore board]({LIVESCORE_BOARD}), which updates "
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
        "## Matches to Watch Today",
        "",
    ]
    watch_templates = [
        ("{home} host {away} in the {league}, with kick-off at {jam} WIB. "
         "Home advantage can matter in fixtures like this, but the visitors "
         "will be just as determined to take something from the game. "
         "Follow the live score and match tracker on the Tigoals board "
         "once the game gets under way."),
        ("One of the standout fixtures of the day sees {home} take on "
         "{away} in the {league} at {jam} WIB. Matches between these sides "
         "are usually competitive, so expect a close contest. Check the "
         "Match Centre link for complete fixture information before "
         "kick-off."),
        ("{away} travel to face {home} in the {league}, starting at "
         "{jam} WIB. Both teams will be chasing all three points, which "
         "should make for an open game. Live scores update every "
         "30 seconds on our scoreboard while the match is in play."),
        ("In the {league}, {home} meet {away} at {jam} WIB. It is one of "
         "the fixtures our readers follow most closely today, and the "
         "result could shape the mood around both clubs this week. "
         "Bookmark the live board so you do not miss a goal."),
        ("{home} versus {away} is on the {league} schedule for {jam} WIB. "
         "Whether you support the home side or the visitors, this is a "
         "fixture worth keeping an eye on. The tracker above the score "
         "list shows momentum as the match unfolds."),
    ]
    for i, m in enumerate(featured[:3]):
        lines += [
            f"### {m['home']} vs {m['away']}",
            "",
            watch_templates[(dt.timetuple().tm_yday + i) % len(watch_templates)].format(
                home=m["home"], away=m["away"], league=m["league"],
                jam=kickoff_label(m, dt)),
            "",
        ]
    lines += [
        "## Full Fixture Schedule",
        "",
        "Below is the complete list of today's fixtures grouped by "
        "competition, with kick-off times converted to Western Indonesia "
        "Time (WIB, UTC+7) for our readers. Use the search and filters on "
        "the live board if you only want to follow one league or club.",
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
        f"status are available on the [Tigoals Livescore board]"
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
        f"[Tigoals Livescore board]({LIVESCORE_BOARD}); full match "
        f"information is available via each fixture's Match Centre link.",
        "",
        "## About This Fixtures Guide",
        "",
        "This daily guide is prepared by the Tigoals Livescore team at "
        "Score808 and Candil Pro Studio to help football fans plan their "
        "matchday. Fixture data is checked every morning, kick-off times "
        "are converted to WIB, and featured matches are selected from "
        "the competitions our readers follow most. Tigoals provides "
        "scores, schedules and match information only; we do not offer "
        "betting services or live streaming of matches. Team and "
        "competition names and logos belong to their respective owners "
        "and are shown for identification purposes.",
        "",
    ]
    return title, "\n".join(lines)


def _font(size, bold=True):
    from PIL import ImageFont
    names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _download_logo(url):
    if not url:
        return None
    try:
        from PIL import Image
        import io
        req = urllib.request.Request(url, headers={"User-Agent": "TigoalsLivescore/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return Image.open(io.BytesIO(resp.read())).convert("RGBA")
    except Exception:
        return None


def _wrap(draw, text, font, max_width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:3]


def make_vs_image(match, dt, out_path):
    """1200x630 featured image: Team A logo VS Team B logo (mobile friendly,
    Google/OG recommended size). Returns True on success."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), (7, 20, 38))
    draw = ImageDraw.Draw(img, "RGBA")
    # gradient-ish background + accent glows
    for y in range(H):
        t = y / H
        draw.line([(0, y), (W, y)], fill=(int(10 + 4 * t), int(30 - 10 * t), int(56 - 18 * t)))
    draw.ellipse([-220, -260, 420, 380], fill=(34, 230, 184, 46))
    draw.ellipse([820, 300, 1420, 900], fill=(56, 189, 248, 46))
    draw.rectangle([0, 0, W, 10], fill=(34, 230, 184))

    def center(text, y, font, fill):
        w = draw.textlength(text, font=font)
        draw.text(((W - w) / 2, y), text, font=font, fill=fill)

    center("TIGOALS LIVESCORE", 44, _font(44), (34, 230, 184))
    center(match["league"].upper()[:48], 104, _font(30, bold=False), (157, 178, 204))

    cy, r = 312, 122
    for cx, logo_url, name in [
        (300, match.get("home_logo"), match["home"]),
        (900, match.get("away_logo"), match["away"]),
    ]:
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(34, 230, 184), width=6)
        logo = _download_logo(logo_url)
        if logo is not None:
            logo.thumbnail((190, 190))
            img.paste(logo, (cx - logo.width // 2, cy - logo.height // 2), logo)
        else:
            initial = (name[:1] or "?").upper()
            f = _font(110)
            w = draw.textlength(initial, font=f)
            draw.text((cx - w / 2, cy - 66), initial, font=f, fill=(11, 32, 56))
        lines = _wrap(draw, name, _font(40), 420)
        ty = cy + r + 22
        for line in lines:
            w = draw.textlength(line, font=_font(40))
            draw.text((cx - w / 2, ty), line, font=_font(40), fill=(242, 246, 252))
            ty += 48

    draw.ellipse([600 - 62, cy - 62, 600 + 62, cy + 62], fill=(250, 204, 21))
    f = _font(52)
    w = draw.textlength("VS", font=f)
    draw.text((600 - w / 2, cy - 34), "VS", font=f, fill=(7, 20, 38))

    center(f"Football Fixtures Today · {date_label(dt)}", H - 46, _font(28, bold=False), (157, 178, 204))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return True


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

    featured = [m for m in matches if priority(m["league"]) < len(PRIORITY)][:5] or matches[:5]
    image_rel = f"assets/images/articles/{date_str}-football-fixtures-today.png"
    image_path = Path(args.out_dir).parent / image_rel
    if not make_vs_image(featured[0], dt, image_path):
        image_rel = None
        print("WARN: featured image skipped (Pillow unavailable)", file=sys.stderr)

    title, content = build_article(matches, dt, image_rel=image_rel)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{date_str}-football-fixtures-today.md"
    path.write_text(content, encoding="utf-8")
    print(f"OK: {path} ({len(matches)} matches) - {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
