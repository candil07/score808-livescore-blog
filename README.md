# Score808 Livescore — Blog GitHub Pages + Artikel Otomatis Harian

Versi blog dari [tigoals.candil.eu.org](https://tigoals.candil.eu.org),
dibangun dengan Jekyll (bawaan GitHub Pages) dan GitHub Actions.

**Cara kerja:** setiap hari pukul **06.00 WIB**, GitHub Actions menjalankan
`scripts/generate_daily_article.py`, yang mengambil jadwal pertandingan
hari itu dari API yang sama dengan situs utama, lalu menerbitkan 1 artikel
"Jadwal Bola Hari Ini, [tanggal]: ..." ke folder `_posts/` dan
meng-commit-nya. GitHub Pages otomatis membangun ulang situsnya.
Tidak perlu server, tidak perlu bayar hosting.

Artikel hanya berisi fakta dari data (tim, kompetisi, jam kick-off WIB,
status, skor) — tidak mengarang statistik/cedera/head-to-head. Jika API
gagal atau tidak ada pertandingan, workflow berhenti dengan status gagal
dan **tidak** menerbitkan artikel kosong.

---

## Langkah pemasangan (sekali saja, ±10 menit)

### 1. Buat repository
1. Login ke GitHub, klik **New repository**.
2. Nama repo: `score808-livescore-blog` (boleh nama lain, sesuaikan langkah 3).
3. Pilih **Public** (GitHub Pages gratis untuk repo public).
4. Jangan centang "Add a README" — klik **Create repository**.

### 2. Upload isi folder ini
Cara termudah tanpa git:
1. Di halaman repo kosong, klik **uploading an existing file**.
2. Drag & drop **seluruh isi folder ini** (bukan foldernya), termasuk
   folder tersembunyi `.github` — file workflow di dalamnya yang
   menjalankan artikel otomatis. Jika drag & drop tidak mengikutkan
   `.github`, buat manual: **Add file → Create new file**, ketik nama
   `.github/workflows/artikel-harian.yml`, lalu salin isinya.
3. Klik **Commit changes**.

Cara git (jika terbiasa):
```bash
git init
git add .
git commit -m "Blog Score808 Livescore + artikel otomatis harian"
git branch -M main
git remote add origin https://github.com/USERNAME/score808-livescore-blog.git
git push -u origin main
```

### 3. Sesuaikan alamat situs di `_config.yml`
Edit 2 baris teratas `_config.yml` (klik file → ikon pensil):
```yaml
url: "https://USERNAME.github.io"
baseurl: "/score808-livescore-blog"
```
Ganti `USERNAME` dengan username GitHub Anda. Ini penting agar canonical,
sitemap, dan link internal benar (SEO).

### 4. Aktifkan GitHub Pages
1. **Settings → Pages**.
2. Source: **Deploy from a branch**, Branch: **main**, folder **/ (root)**.
3. **Save**. Tunggu 1–3 menit, situs live di
   `https://USERNAME.github.io/score808-livescore-blog/`.

### 5. Izinkan Actions menulis artikel
1. **Settings → Actions → General → Workflow permissions**.
2. Pilih **Read and write permissions** → **Save**.
   (Tanpa ini workflow tidak bisa commit artikel.)

### 6. Uji artikel otomatis sekarang
1. Tab **Actions** → **Artikel Harian Otomatis** → **Run workflow**.
2. Tunggu ±1 menit. Jika hijau, artikel hari ini sudah ter-commit ke
   `_posts/` dan situs ter-update otomatis.
3. Jika merah, klik run-nya untuk melihat pesan error (biasanya API
   pertandingan sedang tidak bisa diakses — jalankan ulang nanti).

Setelah itu workflow berjalan sendiri setiap hari pukul 06.00 WIB.
Catatan: jadwal cron GitHub Actions bisa terlambat beberapa menit saat
antre, dan workflow terjadwal di repo fork/nonaktif lama bisa dinonaktifkan
GitHub — sesekali cek tab Actions.

---

## Custom domain (opsional, disarankan untuk SEO)

Alamat `github.io` bisa dipakai, tetapi custom domain terlihat lebih
profesional dan lebih kuat untuk brand, misalnya `blog.candil.eu.org`:

1. Di DNS domain Anda, buat record **CNAME**: `blog` → `USERNAME.github.io`.
2. **Settings → Pages → Custom domain**: isi `blog.candil.eu.org` → Save,
   lalu centang **Enforce HTTPS** setelah sertifikatnya terbit.
3. Ubah `_config.yml` menjadi:
   ```yaml
   url: "https://blog.candil.eu.org"
   baseurl: ""
   ```

## Setelah live — SEO

1. Daftarkan alamat blog ke **Google Search Console** (properti baru),
   submit sitemap: `https://ALAMAT-BLOG/sitemap.xml`
   (sitemap dibuat otomatis oleh plugin jekyll-sitemap).
2. Blog ini **melengkapi**, bukan menggandakan, situs utama: artikel
   menargetkan pencarian "jadwal bola hari ini [tanggal]" dan selalu
   menaut ke situs utama untuk livescore. Jangan menyalin isi homepage
   situs utama ke sini agar tidak saling berebut ranking (kanibalisasi).
3. Tautkan blog ini dari situs utama (menu/footer) dan profil
   YouTube/Facebook agar cepat ditemukan Google.
4. Isi email kontak di `tentang.md` dan `privasi.md`.

## Mengubah jadwal / sumber data

- **Jam terbit:** ubah cron di `.github/workflows/artikel-harian.yml`
  (format UTC; WIB = UTC+7, jadi 06.00 WIB = `0 23 * * *`).
- **API pertandingan:** default sudah memakai API situs utama,
  `https://api.colatv88xd.cc/api/matches?date={date}`, dengan `{date}`
  diganti otomatis tanggal hari itu (WIB) — jangan menulis tanggal tetap
  seperti `date=2026-12-21`, nanti artikelnya berisi pertandingan yang
  sama setiap hari. Generator hanya mengambil sepak bola (`sportId` 1;
  API ini juga memuat basket) dan tidak menerbitkan URL streaming dari
  API ke artikel. Jika API berubah,
  set variable `MATCH_API_URL` di **Settings → Secrets and variables →
  Actions → Variables**, contoh:
  `https://api-baru.example.com/matches?date={date}`
  (`{date}` diganti otomatis dengan tanggal WIB).
- **Uji lokal tanpa API:**
  ```bash
  python scripts/generate_daily_article.py --sample scripts/sample_matches.json --date 2026-12-22
  ```

## Struktur

```
_config.yml                  konfigurasi situs (edit url/baseurl di sini)
index.html                   beranda + artikel terbaru
arsip.md  tentang.md  privasi.md  404.html
_layouts/                    template halaman & artikel (SEO meta + schema)
assets/css/style.css         tampilan (tema gelap seperti situs utama)
_posts/                      artikel (yang harian dibuat otomatis di sini)
scripts/generate_daily_article.py   generator artikel
.github/workflows/artikel-harian.yml jadwal otomatis 06.00 WIB
```
