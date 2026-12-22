#!/usr/bin/env python3
"""Daily vertical fixtures video (1080x1920) for TikTok / YouTube Shorts.

Stadium background is drawn procedurally (no external assets), frames get a
slow zoom, and a synthesized beat + riser hook is muxed in. Data comes from
the same match API as the daily article. Run by GitHub Actions; the MP4 is
uploaded as a workflow artifact for manual download/upload.
"""
import math, os, random, struct, subprocess, sys, wave
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_daily_article import fetch_matches, priority, _download_logo, date_label  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

W, H = 1080, 1920
ACCENT = (250, 204, 21); WHITE = (255, 255, 255); MUTED = (190, 205, 225); DARK = (6, 16, 32)
FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
FONT_REG = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]

def font(size, bold=True):
    for p in (FONT_PATHS if bold else FONT_REG):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def stadium_bg():
    img = Image.new("RGB", (W, H), (5, 14, 30))
    d = ImageDraw.Draw(img, "RGBA")
    # night sky gradient
    for y in range(0, 900):
        t = y / 900
        d.line([(0, y), (W, y)], fill=(int(4 + 10 * t), int(12 + 22 * t), int(30 + 38 * t)))
    # stands: tiered arcs with crowd speckle
    rng = random.Random(7)
    for tier, (top, col) in enumerate([(330, (16, 34, 62)), (500, (20, 42, 74)), (680, (24, 50, 86))]):
        d.ellipse([-420, top - 260, W + 420, top + 560], fill=col)
        for _ in range(2600):
            x = rng.randint(0, W); y = rng.randint(top, top + 240)
            c = rng.choice([(255, 255, 255), (250, 204, 21), (147, 197, 253), (248, 113, 113)])
            d.point((x, y), fill=c + (rng.randint(40, 130),))
    # roof line + floodlights
    d.arc([-420, 70, W + 420, 890], start=15, end=165, fill=(120, 160, 210, 160), width=10)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for cx in (130, W - 130):
        gd.ellipse([cx - 190, -60, cx + 190, 320], fill=(255, 246, 200, 42))
        for r in range(3):
            for c in range(4):
                x, y = cx - 66 + c * 44, 66 + r * 40
                gd.rounded_rectangle([x, y, x + 34, y + 28], radius=6, fill=(255, 252, 230, 255))
    img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(6))).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    # pitch with mowing stripes + centre circle, bottom third
    pitch_top = 1420
    d.polygon([(0, H), (W, H), (900, pitch_top), (180, pitch_top)], fill=(20, 100, 50))
    for i in range(8):
        x_bot = i * W // 8
        x_top = 180 + i * 90
        if i % 2 == 0:
            d.polygon([(x_bot, H), (x_bot + W // 8, H), (x_top + 90, pitch_top), (x_top, pitch_top)],
                      fill=(24, 118, 58))
    d.ellipse([W // 2 - 330, pitch_top + 120, W // 2 + 330, pitch_top + 430],
              outline=(255, 255, 255, 200), width=8)
    d.line([(0, pitch_top), (W, pitch_top)], fill=(255, 255, 255, 200), width=6)
    # dark overlay for text readability
    overlay = Image.new("RGBA", (W, H), (4, 12, 26, 118))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 14], fill=ACCENT)
    return img

def center(d, y, text, f, fill=WHITE):
    d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)
    return y + f.size

def wrap_center(d, y, text, f, max_w=940, fill=WHITE):
    for part in text.split("\n"):
        words, cur = part.split(), ""
        lines = []
        for wd in words:
            if d.textlength(cur + " " + wd, font=f) <= max_w:
                cur = (cur + " " + wd).strip()
            else:
                lines.append(cur); cur = wd
        lines.append(cur)
        for ln in lines:
            y = center(d, y, ln, f, fill) + int(f.size * 0.22)
    return y

def footer(d):
    center(d, H - 210, "livescore.candil.eu.org", font(46), fill=ACCENT)
    center(d, H - 148, "Skor live update tiap 30 detik", font(36, False), fill=MUTED)

def logo_circle(img, url, cx, cy, r, name):
    d = ImageDraw.Draw(img)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE)
    logo = _download_logo(url) if url else None
    if logo:
        logo = logo.convert("RGBA")
        logo.thumbnail((int(r * 1.95), int(r * 1.95)))
        img.paste(logo, (cx - logo.width // 2, cy - logo.height // 2), logo)
    else:
        center(d, cy - 42, (name or "?")[:1].upper(), font(84), fill=DARK)

def frame_hook(dt, total, bg):
    img = bg.copy(); d = ImageDraw.Draw(img)
    center(d, 330, "STOP SCROLL!", font(96), fill=ACCENT)
    wrap_center(d, 480, "JADWAL BOLA\nHARI INI", font(118))
    center(d, 1020, date_label(dt), font(54, False), fill=MUTED)
    d.rounded_rectangle([170, 1150, W - 170, 1290], radius=36, fill=ACCENT)
    center(d, 1190, f"{total} PERTANDINGAN", font(56), fill=DARK)
    footer(d); return img

def frame_featured(m, bg):
    img = bg.copy(); d = ImageDraw.Draw(img)
    center(d, 210, "MATCH UNGGULAN", font(58), fill=ACCENT)
    wrap_center(d, 310, m["league"], font(46, False), fill=MUTED)
    logo_circle(img, m.get("home_logo"), 300, 730, 175, m["home"])
    logo_circle(img, m.get("away_logo"), 780, 730, 175, m["away"])
    d = ImageDraw.Draw(img)
    d.ellipse([W // 2 - 88, 642, W // 2 + 88, 818], fill=ACCENT)
    center(d, 684, "VS", font(74), fill=DARK)
    wrap_center(d, 1000, m["home"], font(66), max_w=900)
    center(d, 1160, "vs", font(48, False), fill=MUTED)
    wrap_center(d, 1250, m["away"], font(66), max_w=900)
    center(d, 1470, f"Kick-off {m['kickoff']} WIB", font(58), fill=ACCENT)
    footer(d); return img

def frame_list(matches, bg):
    img = bg.copy(); d = ImageDraw.Draw(img)
    wrap_center(d, 180, "Pertandingan Besar Lainnya", font(64), fill=ACCENT)
    y = 380
    for m in matches:
        d.rounded_rectangle([60, y, W - 60, y + 148], radius=24, fill=(8, 24, 48))
        d.text((95, y + 20), m["kickoff"], font=font(46), fill=ACCENT)
        name = f"{m['home']} vs {m['away']}"
        while d.textlength(name, font=font(42)) > 880 and len(name) > 12:
            name = name[:-2].rstrip() + "…"
        d.text((95, y + 80), name, font=font(42), fill=WHITE)
        y += 176
    footer(d); return img

def frame_outro(bg):
    img = bg.copy(); d = ImageDraw.Draw(img)
    wrap_center(d, 520, "Pantau Semua\nPertandingan LIVE", font(96))
    wrap_center(d, 880, "Skor, tracker &\nmatch centre lengkap", font(56, False), fill=MUTED)
    d.rounded_rectangle([190, 1160, W - 190, 1310], radius=40, fill=ACCENT)
    center(d, 1202, "LINK DI BIO", font(66), fill=DARK)
    footer(d); return img

def make_audio(path, seconds=15.0):
    """Synthesized hook: riser + 128 BPM kick/hat/bass loop (Am-F-C-G)."""
    sr = 44100; n = int(sr * seconds)
    bpm = 128; beat = 60 / bpm
    roots = [110.0, 87.31, 130.81, 98.0]  # A2 F2 C3 G2
    rng = random.Random(3)
    samples = []
    for i in range(n):
        t = i / sr
        v = 0.0
        if t < 1.0:  # riser sweep into the hook
            f = 300 + 1700 * t
            v += 0.16 * math.sin(2 * math.pi * f * t) * t
            v += 0.05 * rng.uniform(-1, 1) * t
        bt = t - 1.0
        if bt >= 0:
            bar = int(bt / (beat * 4)) % 4
            phase = bt % beat
            v += 0.85 * math.sin(2 * math.pi * (55 + 60 * math.exp(-phase * 30)) * phase) * math.exp(-phase * 9)  # kick
            hat_phase = (bt + beat / 2) % beat
            if hat_phase < 0.05:
                v += 0.14 * rng.uniform(-1, 1) * math.exp(-hat_phase * 90)  # offbeat hat
            eighth = int(bt / (beat / 2)) % 8
            bass_f = roots[bar] * (2 if eighth % 4 == 3 else 1)
            v += 0.30 * math.sin(2 * math.pi * bass_f * bt) * (0.6 + 0.4 * math.sin(2 * math.pi * bt / beat))
            v += 0.10 * math.sin(2 * math.pi * roots[bar] * 4 * bt)  # sparkle
        fade = min(1.0, (seconds - t) / 1.2)
        samples.append(max(-0.95, min(0.95, v * 0.8 * fade)))
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(s * 32767)) for s in samples))

def main():
    tz = ZoneInfo("Asia/Jakarta")
    dt = datetime.now(tz)
    date_str = dt.strftime("%Y-%m-%d")
    matches = fetch_matches(date_str)
    if not matches:
        print("No matches from API; nothing to render."); return 1
    for m in matches:
        m["kickoff"] = m["kickoff"].strftime("%H:%M") if m.get("kickoff") else "--:--"
    featured = sorted(matches, key=lambda m: priority(m["league"]))[:9]
    bg = stadium_bg()
    frames = [frame_hook(dt, len(matches), bg), frame_featured(featured[0], bg),
              frame_list(featured[1:9], bg), frame_outro(bg)]
    out_dir = os.environ.get("VIDEO_OUT_DIR", "video-out")
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for i, fr in enumerate(frames):
        p = os.path.join(out_dir, f"frame{i}.png"); fr.save(p); paths.append(p)
    audio = os.path.join(out_dir, "hook.wav"); make_audio(audio)
    video = os.path.join(out_dir, f"tigoals-fixtures-{date_str}.mp4")
    inputs, filt = [], []
    for i, p in enumerate(paths):
        inputs += ["-loop", "1", "-t", "4", "-i", p]
        filt.append(f"[{i}:v]scale=1296:2304,zoompan=z='1+0.0009*on':d=120:s=1080x1920:fps=30[v{i}]")
    filt.append("[v0][v1]xfade=transition=fade:duration=0.5:offset=3.5[x1]")
    filt.append("[x1][v2]xfade=transition=fade:duration=0.5:offset=7.0[x2]")
    filt.append("[x2][v3]xfade=transition=fade:duration=0.5:offset=10.5,format=yuv420p[v]")
    cmd = ["ffmpeg", "-y", *inputs, "-i", audio, "-filter_complex", ";".join(filt),
           "-map", "[v]", "-map", "4:a", "-r", "30", "-c:v", "libx264",
           "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
           "-shortest", video]
    subprocess.run(cmd, check=True, capture_output=True)
    top = featured[0]
    caption = (f"Jadwal Bola Hari Ini ({dt.strftime('%d %b %Y')}): {top['home']} vs {top['away']} "
               f"dan {len(matches) - 1} pertandingan lainnya! Skor live di livescore.candil.eu.org "
               "#jadwalbola #livescore #tigoals #football #liga1")
    with open(os.path.join(out_dir, "caption.txt"), "w") as f:
        f.write(caption + "\n")
    print(video); print(caption)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
