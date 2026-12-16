# Dokumen Arsitektur Sistem JamSejuk (`ARCHITECTURE.md`)

- **Produk:** JamSejuk (*"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*)
- **Versi Dokumen:** `1.0.0` (Tahap Inisiasi Dokumen Acuan / *Spec-First Gate*)
- **Penanggung Jawab Teknis:** Software Architect / Tech Lead

---

## 1. Ringkasan Eksekutif Arsitektur

**JamSejuk** adalah aplikasi web asisten penentu jendela jam terbaik untuk beraktivitas di luar ruang pada kota-kota di Indonesia tanpa memerlukan akun/login. Agar aplikasi tetap responsif (`< 3 detik` muat halaman awal, `< 10 detik` waktu ambil keputusan) dan dapat dijalankan di layanan *free tier* tanpa biaya server membengkak, arsitektur JamSejuk menerapkan **pemisahan tegas antara Dapur Analitik Terjadwal (OLAP) dan Kasir Pelayan Pengunjung (OLTP)**.

Seluruh penggabungan data cuaca serta kualitas udara, validasi mutu sensor fisik darat (`OpenAQ v3`) vs cadangan model area (`Open-Meteo`), perhitungan *Comfort Window Score* (`0-100`), dan penyusunan kalimat alasan otomatis **diselesaikan satu kali setiap jam di pipa data analitik**. Aplikasi web dan backend API sama sekali tidak memanggil API cuaca eksternal saat pengunjung membuka halaman.

---

## 2. Diagram Batas Sistem (*System Boundaries*) & Alur Data

```mermaid
flowchart LR
    subgraph Sumber["1. Sumber Data Publik"]
        S1["OpenAQ API v3 (Sensor Fisik Darat)"]
        S2["Open-Meteo API (Cuaca & Model Polusi 24/7)"]
    end

    subgraph OLAP["2. Dapur Analitik Per Jam (pipeline/)"]
        P1["Python + dlt (Ingestion Idempotent)"]
        P2["Parquet Lake + DuckDB (Bronze & Silver)"]
        P3["dbt Core: jamsejuk_dbt (Star Schema & Skor Gold)"]
        P4["sync_to_postgres.py (Upsert Atomik 48 Jam)"]
        P1 --> P2 --> P3 --> P4
    end

    subgraph OLTP["3. Lapisan Saji Cepat (backend/ & Database)"]
        D1[("PostgreSQL: jamsejuk_serving (< 50 MB)")]
        B1["FastAPI (/api/v1) + Cache RAM TTLCache"]
        D1 --> B1
    end

    subgraph Web["4. Antarmuka & Distribusi (frontend/)"]
        F1["CDN / Next.js App Router (SSR & ISR /kota/[slug])"]
        F2["Next.js Edge /api/og (Kartu Gambar WA 1200x630)"]
        F3["Browser Pengguna (localStorage + Cookie Tanpa Login)"]
        F1 --> F3
        F2 --> F3
    end

    S1 --> P1
    S2 --> P1
    P4 -->|"INSERT ON CONFLICT"| D1
    P4 -->|"POST /api/v1/internal/cache/warm"| B1
    B1 -->|"JSON Kontrak v1"| F1
    B1 -->|"JSON Meta Kartu"| F2
    F3 -->|"POST /api/v1/feedback (1-Klik)"| B1
    B1 -->|"Simpan Idempotent"| D1
    D1 -.->|"Tarik Harian Siklus Balik V2"| P1
```

### Aturan Batas Tanggung Jawab Antar Modul

1. **`pipeline/` (Pemilik Tunggal Logika Data & Skor):**
   - Menarik data mentah per jam dari `Open-Meteo` dan `OpenAQ v3` menggunakan `dlt` ke arsip `Parquet` (`Bronze`).
   - Menjalankan 4 gerbang uji mutu sensor fisik dan logika *hybrid fallback* (`COALESCE` otomatis ke `Open-Meteo` jika sensor fisik mati, tidak segar `> 3 jam`, di luar batas wajar, atau membeku) di `DuckDB` + `dbt Core` (`jamsejuk_dbt`).
   - Menghitung skor kenyamanan (`0-100`) untuk 3 mode aktivitas baku (`olahraga_lari`, `komuter_motor`, `santai_keluarga`), menerapkan *safety cap*, serta menyusun 1 kalimat alasan otomatis berbahasa Indonesia.
   - Mendorong (*upsert*) hanya 3 tabel `gold_*` berhorison 48 jam aktif ke `PostgreSQL`.
2. **`backend/` (Pelayan Baca Tipis & Penjaga Gerbang Feedback):**
   - Dilarang mengimpor pustaka berat pipa analitik (`dbt`, `duckdb`, `dlt`, `pyarrow`) maupun memanggil `Open-Meteo`/`OpenAQ`.
   - Menyajikan endpoint REST API `/api/v1/*` dari cache memori RAM (`TTLCache`) atau kueri terindeks `PostgreSQL`.
   - Menerima kiriman tombol *feedback* 1-klik ke tabel `app_user_feedback` dengan perlindungan anti-duplikat (*idempotency constraint*) dan pembatas laju (*rate limit* per IP).
3. **`frontend/` (Pengalaman Keputusan Mobile-First, SEO Kota, & Kartu OG):**
   - Menampilkan rekomendasi instan tanpa login dengan sinkronisasi `localStorage` (`jamsejuk_pref_v1`, `jamsejuk_fb_locks_v1`) dan *cookie* ringan (`jamsejuk_city`, `jamsejuk_mode`).
   - Wajib selalu menampilkan string jam sesuai **zona waktu resmi kota tujuan** (`WIB`, `WITA`, `WIT`), tidak pernah mengonversi ke jam perangkat pengunjung.
   - Merender gambar kartu bagikan WhatsApp (`1200x630 px`) melalui Next.js `app/api/og` (`next/og`) dengan parameter anti-basi `?slot=YYYYMMDDHH`.

---

## 3. Standar Konvensi & Identitas Baku Lintas Tim

Seluruh dokumen produk, model `dbt`, skema `FastAPI`, dan kode `Next.js` **wajib** mematuhi pengenal baku berikut tanpa variasi penulisan:

| Komponen | Nilai Baku (Canonical Standard) |
| :--- | :--- |
| **Nama Produk** | `JamSejuk` |
| **Kode Mode Aktivitas (`activity`)** | `olahraga_lari`, `komuter_motor`, `santai_keluarga` |
| **Daftar 9 Kota V1 (`city_slug`)** | `jakarta`, `bandung`, `surabaya`, `yogyakarta`, `semarang`, `medan` (`Asia/Jakarta` / `WIB`); `denpasar`, `makassar` (`Asia/Makassar` / `WITA`); `jayapura` (`Asia/Jayapura` / `WIT`) |
| **Tipe Sumber Data (`data_source_type`)** | `sensor_fisik`, `estimasi_model` |
| **Status Keputusan (`decision_status`)** | `ideal` (`skor >= 75`), `compromise` (`50 <= skor <= 74`), `no_ideal_window` (semua jendela `< 50` atau terkena *safety cap*) |
| **Status Kesegaran (`freshness_status`)** | `fresh` (`< 120 menit`), `stale_warning` (`120 - 360 menit`), `stale_critical` (`> 360 menit`) |
| **Mode Horison Waktu (`horizon_mode`)** | `hari_ini` (`< 21:00` waktu lokal kota), `besok` (`>= 21:00` waktu lokal kota) |
| **Kunci Penyimpanan Browser** | `localStorage`: `jamsejuk_pref_v1`, `jamsejuk_fb_locks_v1` \| `Cookie`: `jamsejuk_city`, `jamsejuk_mode` |

---

## 4. Strategi Caching 3 Lapis & Efisiensi Free Tier

Karena pembaruan cuaca dan polusi berjalan per jam untuk `9 kota x 3 aktivitas = 27 variasi keputusan` (ukuran aktif di memori `< 1 MB`), beban kueri ke `PostgreSQL` dipangkas `> 95%` melalui tiga lapis:

1. **Lapis 1 (HTTP Edge / CDN Cache & Next.js ISR):**
   - Endpoint baca memasang header `Cache-Control: public, s-maxage=900, stale-while-revalidate=2700`.
   - Halaman publik SEO `/kota/[slug]` menggunakan *Incremental Static Regeneration* (`revalidate = 900` detik / 15 menit).
2. **Lapis 2 (In-Memory RAM Cache di FastAPI Tanpa Redis):**
   - `cachetools.TTLCache(maxsize=128, ttl=600)` menyimpan respons JSON matang langsung di RAM proses `FastAPI`.
   - Setelah `sync_to_postgres.py` selesai memperbarui tabel Gold setiap jam, pipa memanggil `POST /api/v1/internal/cache/warm` (berbekal header `X-JamSejuk-Token`) untuk menyegarkan isi cache RAM seketika, sehingga database serverless (`Neon`/`Supabase`) dapat kembali ke mode tidur hemat kuota komputasi.
3. **Lapis 3 (Indeks Komposit & Koneksi Ramping PostgreSQL):**
   - Tabel `gold_daily_decisions` dan `gold_hourly_scores` memakai *covering primary/composite index* berbasis `(city_slug, activity, ...)`.
   - `FastAPI` memakai `asyncpg` dengan kolam koneksi hemat (`min_size=0, max_size=4`) agar kompatibel dengan `PgBouncer` pada layanan gratis.

---

## 5. Catatan Keputusan Arsitektur (*Architecture Decision Records* / ADR)

### ADR-001: Pemisahan `DuckDB + Parquet` (Analitik) dari `PostgreSQL` (Serving 48 Jam)
- **Konteks:** Layanan gratis PostgreSQL membatasi ruang simpan (`500 MB`) dan jam aktif CPU, sedangkan pembelajaran Data Engineering membutuhkan histori data mentah serta skema bintang (*Star Schema*) berlapis.
- **Keputusan:** Simpan seluruh histori `Bronze`/`Silver` di file `Parquet` + `DuckDB` dan dorong hanya jendela aktif 48 jam (`< 50 MB`) ke `PostgreSQL`.
- **Konsekuensi:** Biaya database tetap nol rupiah, kueri API sangat ringan, dan histori tetap utuh untuk kalibrasi skor V2.

### ADR-002: Render Gambar Kartu Bagikan (`1200x630`) di Next.js Edge (`next/og`)
- **Konteks:** Merender gambar kartu pratinjau WhatsApp dengan browser *headless* (Puppeteer/Playwright) di backend Python memakan `> 400 MB` RAM dan rawan gagal di *free tier*.
- **Keputusan:** Gunakan `ImageResponse` (`next/og`) pada rute `frontend/src/app/api/og/route.tsx` yang membaca JSON ringan dari endpoint `/api/v1/cities/{city_slug}/share-meta`.
- **Konsekuensi:** *Container* Python `backend/` tetap sangat kecil, dan pembuatan kartu PNG berlangsung `< 200 ms` dengan dukungan cache CDN lewat `?slot=YYYYMMDDHH`.

### ADR-003: Umpan Balik 1-Klik Anonim Bersifat *Idempotent*
- **Konteks:** Produk menolak fitur login di V1 demi kecepatan keputusan `< 10 detik`, tetapi membutuhkan data lapangan pengguna untuk menguji dan mengkalibrasi rumus *Comfort Window Score*.
- **Keputusan:** Gunakan UUID acak anonim di browser (`anon_client_id`), kunci unik `UNIQUE(anon_client_id, city_slug, activity, hour_slot_utc)` dengan `ON CONFLICT DO NOTHING`, dan pembatas laju `10 klik/menit` per IP.
- **Konsekuensi:** Privasi pengguna terjaga penuh (tanpa email/data pribadi), klik ganda tidak mengotori tabel analitik, dan siklus data tertutup (*closed-loop telemetry*) tetap berjalan.

---

## 6. Struktur Monorepo & Catatan Perkakas Lokal Tim

```text
JamSejuk/
├── .github/workflows/           # Otomasi cron pipa per jam & CI pengujian
├── docs/                        # Satu sumber kebenaran spesifikasi (Docs-First)
│   ├── product/                 # PRD.md & SCORING_METHODOLOGY.md (+ golden test vectors)
│   ├── architecture/            # ARCHITECTURE.md & API_CONTRACT.md
│   ├── data/                    # DATA_ENGINEERING_SPEC.md
│   ├── frontend/                # FRONTEND_TDD.md
│   ├── growth/                  # BRAND_AND_SEO_SPEC.md
│   ├── ux-copy/                 # MICROCOPY_AND_CONTENT_GUIDE.md
│   └── guides/                  # RUNBOOK.md & panduan operasional
├── pipeline/                    # Python 3.11 + dlt + DuckDB + dbt Core (pyproject.toml sendiri)
├── backend/                     # Python 3.11 + FastAPI + asyncpg (pyproject.toml tipis)
├── frontend/                    # Next.js App Router + TypeScript + Tailwind CSS
├── docker-compose.yml           # Orkestrasi lokal PostgreSQL + FastAPI + Frontend
├── .env.example                 # Contoh variabel lingkungan
└── README.md                    # Dokumentasi utama proyek & portofolio
```

### Catatan Lingkungan Eksekusi Lokal (Penting untuk Seluruh Developer)
Pada mesin pengembangan Windows ini:
- Perintah `python` bawaan PATH mengarah ke alias kosong Microsoft Store. Gunakan **`uv`** (`C:\Users\LENOVO\AppData\Local\com.LangflowDesktop\uv\uv.exe`) atau peluncur resmi **`py -3.11`** (CPython `3.11.16` terpasang dan paling stabil untuk `dbt-duckdb`, `dlt`, serta `asyncpg`).
- Lingkungan `Node.js v22.23.2` dan `npm` tersedia di `C:\Users\LENOVO\AppData\Local\hermes\node\`, serta `Docker` tersedia di `C:\Program Files\Docker\Docker\resources\bin\docker.exe`.
