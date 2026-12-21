#!/usr/bin/env python3
"""
Generate 1 artikel jadwal bola per hari untuk GitHub Pages (Jekyll).

Sumber data: API pertandingan yang sama dengan yang dipakai situs utama
Score808 (api.colatv88xd.cc). Ganti lewat environment variable
MATCH_API_URL bila API berubah. Format URL boleh mengandung {date}
yang akan diganti tanggal WIB format YYYY-MM-DD.

Contoh:
    python scripts/generate_daily_article.py
    python scripts/generate_daily_article.py --date 2026-12-22
    python scripts/generate_daily_article.py --sample scripts/sample_matches.json

Prinsip:
- Hanya menulis fakta dari data (tim, kompetisi, jam, status, skor).
  Tidak mengarang statistik, cedera, atau head-to-head.
- Jika API gagal / tidak ada pertandingan: exit 1, tidak menerbitkan
  artikel kosong. Workflow GitHub Actions akan terlihat gagal sehingga
  bisa dijalankan ulang manual.
- Jika artikel tanggal itu sudah ada, isinya diperbarui (bukan duplikat).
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
DEFAULT_API = "https://api.colatv88xd.cc/api/matches?date={date}"
MAX_MATCHES = 80

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]

# Kompetisi yang diprioritaskan tampil di atas & jadi "pertandingan pilihan"
PRIORITAS = [
    "indonesia", "liga 1", "premier league", "champions league",
    "la liga", "serie a", "bundesliga", "ligue 1", "europa league",
    "fa cup", "copa del rey", "eredivisie", "saudi",
]

INTRO_TEMPLATES = [
    (
        "Ada {total} pertandingan sepak bola yang terjadwal pada {tanggal}. "
        "Artikel ini merangkum jadwal lengkapnya dalam waktu Indonesia (WIB), "
        "mulai dari {leagues}, beserta pertandingan pilihan yang paling "
        "layak ditunggu hari ini."
    ),
    (
        "Pecinta bola disuguhi {total} pertandingan pada {tanggal}. "
        "Berikut jadwal lengkapnya dalam WIB dari kompetisi seperti "
        "{leagues}, lengkap dengan jam kick-off dan status pertandingan."
    ),
    (
        "Jadwal bola hari ini, {tanggal}, diisi {total} pertandingan dari "
        "berbagai kompetisi, termasuk {leagues}. Simak daftar lengkapnya "
        "di bawah ini agar tidak melewatkan kick-off tim favorit Anda."
    ),
]


def tanggal_id(dt):
    return f"{HARI[dt.weekday()]}, {dt.day} {BULAN[dt.month - 1]} {dt.year}"


def parse_time(value):
    """matchTime dari API bisa detik, milidetik, atau string ISO."""
    if value in (None, ""):
        return None
    try:
        ts = float(value)
        if ts < 100_000_000_000:  # detik -> milidetik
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
    if "live" in text or match.get("liveStatus") == 2 or code == 2:
        return "LIVE"
    if code == 4 or "half" in text or text == "ht":
        return "HT"
    if code in (3, 8, 9) or re.search(r"finished|complete|ended|full.?time|^ft$", text):
        return "FT"
    return "Belum mulai"


def priority(league):
    name = league.lower()
    for i, key in enumerate(PRIORITAS):
        if key in name:
            return i
    return len(PRIORITAS)


def clean(text):
    return str(text or "").replace("|", "-").strip()


def jam_label(match, dt):
    """Jam kick-off WIB; beri tanggal bila jatuh di hari berikutnya
    (pertandingan Eropa dini hari)."""
    ko = match["kickoff"]
    if not ko:
        return "--.--"
    label = ko.strftime("%H.%M")
    if ko.date() != dt.date():
        label += f" ({ko.day} {BULAN[ko.month - 1][:3]})"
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
        # API ini juga memuat basket (sportId 2) dll. Artikel ini khusus
        # sepak bola, jadi hanya ambil sportId 1 bila field-nya ada.
        sport = m.get("sportId", m.get("sport_id"))
        if sport is not None and str(sport) != "1":
            continue
        # Nama kompetisi/tim utama dari API berbahasa Vietnam; versi
        # Inggrisnya (bila ada) tersedia di node_api_data. Utamakan itu
        # agar artikel berbahasa Indonesia tidak penuh nama Vietnam.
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
                "league": league or "Sepak Bola",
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
    tanggal = tanggal_id(dt)
    groups = OrderedDict()
    for m in matches:
        groups.setdefault(m["league"], []).append(m)
    leagues = list(groups.keys())
    league_phrase = ", ".join(leagues[:4])
    if len(leagues) > 4:
        league_phrase += ", dan kompetisi lainnya"

    featured = [m for m in matches if priority(m["league"]) < len(PRIORITAS)][:5] or matches[:5]
    top = featured[0]
    title = (
        f"Jadwal Bola Hari Ini, {tanggal}: "
        f"{top['home']} vs {top['away']} dan {len(matches) - 1} Pertandingan Lainnya"
    )
    description = (
        f"Jadwal bola hari ini {tanggal} lengkap dengan jam kick-off WIB, "
        f"termasuk {top['home']} vs {top['away']} dan pertandingan "
        f"liga dunia lainnya."
    )
    if len(description) > 160:
        description = description[:157].rsplit(" ", 1)[0] + "..."

    intro = INTRO_TEMPLATES[dt.timetuple().tm_yday % len(INTRO_TEMPLATES)].format(
        total=len(matches), tanggal=tanggal, leagues=league_phrase
    )

    lines = [
        "---",
        f"title: {yaml_str(title)}",
        f"description: {yaml_str(description)}",
        f"date: {dt.strftime('%Y-%m-%d')} 06:00:00 +0700",
        "categories: [Jadwal Bola]",
        "tags: [" + ", ".join(yaml_str(x) for x in leagues[:6]) + "]",
        "---",
        "",
        intro,
        "",
        f"Untuk mengikuti skor yang sedang berjalan, buka halaman "
        f"[Score808 Livescore]({MAIN_SITE}) yang diperbarui selama "
        f"pertandingan berlangsung.",
        "",
        "## Pertandingan Pilihan Hari Ini",
        "",
    ]
    for m in featured:
        jam = jam_label(m, dt)
        lines.append(
            f"- **{m['home']} vs {m['away']}** — {m['league']}, "
            f"kick-off pukul {jam} WIB."
        )
    lines += [
        "",
        "Pertandingan-pertandingan di atas dipilih dari kompetisi yang "
        "paling banyak diikuti pembaca Indonesia. Jadwal dapat berubah "
        "mengikuti keputusan penyelenggara, jadi periksa kembali jam "
        "kick-off menjelang pertandingan.",
        "",
        "## Jadwal Lengkap Pertandingan",
        "",
    ]
    for league, items in groups.items():
        lines += [f"### {league}", "", "| Jam (WIB) | Pertandingan | Skor / Status |",
                  "|---|---|---|"]
        for m in sorted(items, key=lambda x: x["kickoff"] or datetime.max.replace(tzinfo=WIB)):
            jam = jam_label(m, dt)
            if m["status"] in ("LIVE", "HT", "FT") and m["home_score"] != "" and m["away_score"] != "":
                skor = f"{m['home_score']} - {m['away_score']} ({m['status']})"
            else:
                skor = m["status"]
            lines.append(f"| {jam} | {m['home']} vs {m['away']} | {skor} |")
        lines.append("")

    lines += [
        "## Cara Memantau Skor Langsung",
        "",
        f"Selama pertandingan berjalan, skor dan status LIVE, HT, dan FT "
        f"dapat dipantau di [Score808 Livescore]({MAIN_SITE}). Halaman "
        f"tersebut juga memuat hasil akhir dan highlight pertandingan "
        f"yang sudah selesai.",
        "",
        "## Pertanyaan Umum",
        "",
        f"### Pertandingan apa saja yang dimainkan pada {tanggal}?",
        "",
        f"Ada {len(matches)} pertandingan terjadwal, di antaranya "
        f"{top['home']} vs {top['away']} dari {top['league']}, serta "
        f"pertandingan dari {league_phrase}. Daftar lengkapnya ada pada "
        f"tabel jadwal di atas.",
        "",
        "### Jam berapa kick-off pertandingan hari ini?",
        "",
        "Semua jam pada artikel ini menggunakan Waktu Indonesia Barat "
        "(WIB). Pertandingan pilihan hari ini dimulai pukul "
        + jam_label(top, dt)
        + f" WIB ({top['home']} vs {top['away']}).",
        "",
        "### Di mana melihat skor langsung dan hasil akhir?",
        "",
        f"Skor langsung, hasil akhir, dan highlight tersedia di "
        f"[Score808 Livescore]({MAIN_SITE}).",
        "",
    ]
    return title, "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="Tanggal artikel YYYY-MM-DD (default: hari ini WIB)")
    parser.add_argument("--sample", help="Pakai file JSON contoh, bukan API")
    parser.add_argument("--out-dir", default="_posts", help="Folder output (default _posts)")
    args = parser.parse_args()

    if args.date:
        dt = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=WIB)
    else:
        dt = datetime.now(WIB)
    date_str = dt.strftime("%Y-%m-%d")

    try:
        matches = fetch_matches(date_str, args.sample)
    except Exception as exc:  # API down / format berubah
        print(f"ERROR: gagal mengambil data pertandingan: {exc}", file=sys.stderr)
        return 1

    if not matches:
        print(f"ERROR: tidak ada pertandingan untuk {date_str}; artikel tidak diterbitkan.",
              file=sys.stderr)
        return 1

    title, content = build_article(matches, dt)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{date_str}-jadwal-bola-hari-ini.md"
    path.write_text(content, encoding="utf-8")
    print(f"OK: {path} ({len(matches)} pertandingan) - {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
