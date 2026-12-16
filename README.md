# JamSejuk

> **"Cari jam paling sejuk dan nyaman sebelum keluar rumah."**

**JamSejuk** adalah aplikasi web asisten penentu jendela waktu terbaik untuk beraktivitas di luar ruang bagi warga kota di Indonesia, tanpa login dan dirancang agar keputusan terbaca dalam kurang dari 10 detik. Proyek ini dibangun sebagai produk nyata sekaligus portofolio rekayasa data *end-to-end* yang menghubungkan pipa data analitik modern (`dlt`, `Parquet`, `DuckDB`, `dbt Core`) ke layanan web cepat (`PostgreSQL`, `FastAPI`, `Next.js`).

> **Status Proyek Saat Ini:** **Rilis V1.0 Siap Pakai (Fase 1 *Docs-First Gate* & Fase 2 *End-to-End Implementation* Selesai)** - Seluruh dokumen spesifikasi di [`docs/`](docs/) telah dikunci dan diimplementasikan utuh pada [`pipeline/`](pipeline/), [`backend/`](backend/), serta [`frontend/`](frontend/), lengkap dengan pengujian otomatis (`dbt test`, `pytest`, `Vitest`, `next build`) dan sinkronisasi data cuaca nyata 9 kota Indonesia.

---

## 1. Visi & Masalah yang Diselesaikan

Aplikasi cuaca biasa hanya menyodorkan tabel suhu dan indeks polusi mentah, sementara pengguna di lapangan menghadapi tiga masalah nyata:

1. **Ilusi Suhu Pagi & Sore Tropis:** Suhu udara `26°C` sering terasa seperti `32°C` di kulit (*apparent temperature*) akibat kelembapan tinggi, sembari partikel debu halus (`PM2.5`) mengendap di jam-jam tertentu.
2. **Kebutuhan Berbeda Tiap Aktivitas:** Jam paling pas untuk **Olahraga / Lari** (`olahraga_lari`), **Komuter Motor** (`komuter_motor`), dan **Santai / Keluarga** (`santai_keluarga`) tidak sama karena perbedaan sensitivitas terhadap polusi, hujan, angin, dan sinar UV.
3. **Sensor Udara Lokal yang Kerap Terputus:** Stasiun sensor fisik darat di Indonesia jumlahnya terbatas dan sewaktu-waktu mati atau membeku. JamSejuk memprioritaskan sensor fisik **OpenAQ v3** yang lolos 4 gerbang uji mutu, lalu otomatis beralih (*hybrid fallback*) ke model **Open-Meteo** dengan lencana sumber data yang jujur.

### Cakupan V1
- **9 Kota Lintas 3 Zona Waktu Indonesia:** `jakarta` (bawaan), `bandung`, `surabaya`, `yogyakarta`, `semarang`, `medan` (`WIB`), `denpasar`, `makassar` (`WITA`), serta `jayapura` (`WIT`).
- **Keputusan Cepat Tanpa Login:** Menyimpan preferensi kota dan mode aktivitas di browser (`localStorage` + *cookie*), menampilkan 2 jendela jam terbaik, rentang jam yang dihindari, pergeseran otomatis ke *"Rekomendasi Besok"* setelah pukul `21:00` lokal, halaman publik SEO `/kota/[slug]`, kartu bagikan WhatsApp (`1200x630`), dan tombol *feedback* 1-klik anonim.

---

## 2. Arsitektur Sistem Ringkas (*OLAP vs OLTP*)

Untuk menjaga performa muat `< 3 detik` dengan biaya server nol di layanan *free tier*, JamSejuk memisahkan **dapur analitik per jam (`OLAP`)** dari **lapisan saji cepat (`OLTP`)**. Server web tidak pernah menghitung ulang rumus skor ataupun memanggil API cuaca secara langsung saat halaman dibuka.

```mermaid
flowchart LR
    subgraph Sumber["1. Sumber Data Publik"]
        S1["OpenAQ API v3 (Sensor Fisik Darat)"]
        S2["Open-Meteo API (Cuaca & Model Polusi)"]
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
        B1["FastAPI (/api/v1) + RAM TTLCache"]
        D1 --> B1
    end

    subgraph Web["4. Antarmuka & Distribusi (frontend/)"]
        F1["Next.js App Router (SSR & ISR /kota/[slug])"]
        F2["Next.js Edge /api/og (Kartu WhatsApp 1200x630)"]
        F3["Browser Pengguna (Tanpa Login + Feedback 1-Klik)"]
        F1 --> F3
        F2 --> F3
    end

    S1 --> P1
    S2 --> P1
    P4 -->|"Upsert Gold"| D1
    P4 -->|"Warm Cache RAM"| B1
    B1 -->|"JSON v1"| F1
    B1 -->|"Meta Kartu"| F2
    F3 -->|"POST /api/v1/feedback"| B1
    B1 -->|"Simpan Idempotent"| D1
    D1 -.->|"Tarik Harian Kalibrasi V2"| P1
```

---

## 3. Peta Indeks Dokumen Spesifikasi (`docs/`)

Seluruh keputusan produk, matematis, data, dan antarmuka dikunci terlebih dahulu di folder [`docs/`](docs/):

| Kelompok | Dokumen | Ringkasan Isi & Peran dalam Proyek |
| :--- | :--- | :--- |
| **Produk & Skor** | [`docs/product/PRD.md`](docs/product/PRD.md) | Visi V1, persona, kebutuhan fungsional (`FR-01` s.d. `FR-07`), *non-goals*, aturan *edge cases* (`EC-01` s.d. `EC-06`), dan kriteria lulus rilis (`AC-01` s.d. `AC-06`). |
| **Produk & Skor** | [`docs/product/SCORING_METHODOLOGY.md`](docs/product/SCORING_METHODOLOGY.md) | Rumus matematis *Comfort Window Score* (`0-100`), normalisasi 5 variabel, pembobotan 3 aktivitas, *safety cap*, aturan alasan SQL deterministik, dan penangan pembulatan lintas mesin. |
| **Produk & Skor** | [`docs/product/golden_test_vectors.json`](docs/product/golden_test_vectors.json) | 11 vektor uji numerik baku (9 per jam + 2 agregasi harian lintas `WIB`/`WITA`/`WIT`) untuk pengujian otomatis `dbt` dan `pytest`. |
| **Arsitektur & API** | [`docs/architecture/ARCHITECTURE.md`](docs/architecture/ARCHITECTURE.md) | Batas tanggung jawab `OLAP`/`OLTP`, identitas baku lintas tim, strategi *caching* 3 lapis, dan *Architecture Decision Records* (ADR-001 s.d. ADR-003). |
| **Arsitektur & API** | [`docs/architecture/API_CONTRACT.md`](docs/architecture/API_CONTRACT.md) & [`openapi.json`](docs/architecture/openapi.json) | Skema 4 tabel saji (`gold_cities`, `gold_hourly_scores`, `gold_daily_decisions`, `app_user_feedback`) dan kontrak lengkap endpoint REST `/api/v1/*`. |
| **Data Engineering** | [`docs/data/DATA_ENGINEERING_SPEC.md`](docs/data/DATA_ENGINEERING_SPEC.md) | Kontrak ingestion `dlt` (`Open-Meteo` & `OpenAQ v3` dengan *graceful fallback*), tabel referensi 9 kota, *Star Schema* `jamsejuk_dbt`, 4 gerbang mutu SQL, dan sinkronisasi atomik. |
| **Frontend** | [`docs/frontend/FRONTEND_TDD.md`](docs/frontend/FRONTEND_TDD.md) | Arsitektur rute `Next.js` App Router (`/` dan `/kota/[slug]`), sketsa *wireframe* mobile-first, hierarki komponen, kontrak TypeScript, *localStorage*, dan alur `/api/og`. |
| **Growth & SEO** | [`docs/growth/BRAND_AND_SEO_SPEC.md`](docs/growth/BRAND_AND_SEO_SPEC.md) | Posisi merek, strategi SEO anti-bentrok layanan AC untuk 9 halaman kota, palet warna aksesibel, desain kartu OG `1200x630`, serta templat pesan WhatsApp. |
| **UX Copy & Docs** | [`docs/ux-copy/MICROCOPY_AND_CONTENT_GUIDE.md`](docs/ux-copy/MICROCOPY_AND_CONTENT_GUIDE.md) | Prinsip bahasa tenang, kamus *tooltip* 1 kalimat istilah teknis untuk awam, serta teks baku seluruh status normal, hari buruk, data terlambat, dan tombol *feedback*. |
| **Operasional** | [`docs/guides/RUNBOOK.md`](docs/guides/RUNBOOK.md) | Panduan menjalankan mode lokal tanpa Docker maupun Docker Compose, pemantauan kesehatan, dan pemulihan gangguan pipa data di *free tier*. |

---

## 4. Tumpukan Teknologi (*Tech Stack*)

| Lapisan | Teknologi Utama | Alasan Pemilihan |
| :--- | :--- | :--- |
| **Ingestion & Data Lake** | `Python 3.11` + `dlt` + `Parquet` | Penarikan API terstruktur dan *idempotent* dengan penyimpanan histori mentah berbiaya nol di file `Parquet`. |
| **Gudang Data & Transformasi** | `DuckDB` + `dbt Core` (`dbt-duckdb`) | Pemodelan `Bronze -> Silver (Star Schema) -> Gold` dan uji mutu data (`dbt test`) cepat secara lokal tanpa menyewa *cloud warehouse* mahal. |
| **Database Saji (`OLTP`)** | `PostgreSQL` + `SQLite` (*Dual-Driver*) | Menyimpan jendela aktif 48 jam (`< 50 MB`) untuk produksi (`Neon`/`Supabase`/`Docker`) sekaligus mendukung eksekusi lokal instan tanpa Docker lewat `SQLite`. |
| **Backend API** | `FastAPI` + `asyncpg` + `TTLCache` + `Pydantic` | Server pembaca tipis berlatensi rendah dengan cache RAM internal tanpa ketergantungan Redis atau pustaka olah data berat. |
| **Antarmuka & Kartu Bagikan** | `Next.js` (App Router) + `TypeScript` + `Tailwind CSS` + `next/og` | Mendukung SSR/ISR untuk halaman SEO kota (`/kota/[slug]`) serta pembuatan gambar kartu WhatsApp `1200x630 px` secara ringan di Edge. |
| **Orkestrasi & CI** | `GitHub Actions` + `Docker Compose` + `uv` | Jadwal penarikan per jam otomatis, pengujian CI terpadu, dan kemudahan replikasi lingkungan lokal. |

---

## 5. Struktur Folder Monorepo

```text
JamSejuk/
├── .github/workflows/           # Otomasi jadwal pipa per jam & CI pengujian
├── docs/                        # Dokumentasi spesifikasi terpusat (Docs-First Gate)
│   ├── architecture/            # ARCHITECTURE.md, API_CONTRACT.md, & openapi.json
│   ├── data/                    # DATA_ENGINEERING_SPEC.md
│   ├── frontend/                # FRONTEND_TDD.md
│   ├── growth/                  # BRAND_AND_SEO_SPEC.md
│   ├── guides/                  # RUNBOOK.md (panduan operasional & troubleshooting)
│   ├── product/                 # PRD.md, SCORING_METHODOLOGY.md, golden_test_vectors.json
│   └── ux-copy/                 # MICROCOPY_AND_CONTENT_GUIDE.md
├── pipeline/                    # [OLAP] Python + dlt + DuckDB + jamsejuk_dbt + sync Postgres
│   ├── data/                    # Arsip Parquet Bronze & berkas DuckDB lokal
│   ├── dbt/                     # Proyek dbt Core (seeds, models bronze/silver/gold, tests)
│   └── ingestion/               # Sumber data Open-Meteo, OpenAQ v3, & tarik feedback V2
├── backend/                     # [OLTP] FastAPI (/api/v1) + cache RAM + koneksi asyncpg
│   ├── app/
│   │   ├── api/v1/              # Endpoint cities, recommendations, share-meta, feedback, health
│   │   └── schemas/             # Validasi kontrak Pydantic
│   ├── migrations/              # Skema DDL PostgreSQL (001_init_serving.sql)
│   └── tests/                   # Pengujian unit & integrasi API (pytest)
├── frontend/                    # [WEB] Next.js App Router, komponen mobile-first, & /api/og
├── .env.example                 # Templat variabel lingkungan lokal
├── .gitignore                   # Aturan pengecualian Git (data lokal, venv, node_modules)
├── docker-compose.yml           # Orkestrasi kontainer PostgreSQL 16, FastAPI, & Next.js
├── Makefile                     # Pintasan perintah pengembangan (Linux/macOS/Git Bash)
└── README.md                    # Dokumentasi induk proyek ini
```

---

## 6. Peta Jalan Pembangunan 4 Tahap (Setelah Gerbang Dokumen Fase 1)

| Tahap | Fokus Pembangunan | Hasil Terukur (*Deliverables*) |
| :--- | :--- | :--- |
| **Tahap 1: Ingestion & Danau Data** | Menarik data mentah per jam dari `Open-Meteo` & `OpenAQ v3` memakai `Python + dlt` (dengan *graceful fallback* bila `OPENAQ_API_KEY` kosong). | Partisi file `Parquet` *Bronze* berpartisi tanggal dengan kunci idempoten berjalan mulus tanpa duplikasi baris. |
| **Tahap 2: Gudang Data `dbt` & Mutu** | Membangun model `Bronze -> Silver (Star Schema)` di `DuckDB` + `dbt Core`, konversi `WIB`/`WITA`/`WIT`, dan 4 gerbang uji mutu sensor. | Seluruh model `dim_*` / `fact_*` terbentuk dan lolos `dbt test` (anti-membeku, rentang wajar, dan fallback otomatis). |
| **Tahap 3: Skor Gold, Postgres, & API** | Implementasi *Comfort Window Score* (`0-100`) + 11 *golden test vectors*, `sync_to_postgres.py`, serta server `FastAPI` dengan *cache* 3 lapis. | Endpoint `/api/v1/*` melayani respons JSON sesuai `API_CONTRACT.md` dan lolos uji kontrak serta pembatas laju *feedback*. |
| **Tahap 4: Web UI, Kartu OG, & Siklus Balik** | Membangun antarmuka *mobile-first* `Next.js`, halaman SEO 9 kota `/kota/[slug]`, kartu `/api/og` WhatsApp, tombol *feedback* 1-klik, dan otomasi *GitHub Actions*. | Aplikasi memenuhi 6 kriteria rilis (`AC-01` s.d. `AC-06`) dan siap dipakai komunitas sekaligus dipamerkan sebagai portofolio *end-to-end*. |

---

## 7. Menjalankan Aplikasi Secara Lokal

Panduan operasional lengkap (termasuk mode kontainer `Docker Compose` dan prosedur *troubleshooting*) tersedia di [`docs/guides/RUNBOOK.md`](docs/guides/RUNBOOK.md).

1. **Salin konfigurasi lingkungan (opsional untuk mulai cepat tanpa Docker):**
   Salin [`.env.example`](.env.example) menjadi `.env`. Bila `OPENAQ_API_KEY` dibiarkan kosong saat belajar lokal, pipa otomatis berjalan mulus memakai mode *graceful fallback* `Open-Meteo`, dan penyimpanan saji otomatis memakai `SQLite` lokal (`pipeline/data/jamsejuk_serving_local.sqlite3`) tanpa perlu menyalakan Docker.
2. **Pintasan perintah (`Makefile` untuk Linux/macOS/Git Bash):**
   Tersedia target `make ingest`, `make pull-feedback`, `make transform`, `make sync`, `make backend`, `make frontend`, dan `make test` pada [`Makefile`](Makefile).
3. **Untuk pengguna Windows PowerShell (tanpa GNU `make` maupun Docker):**
   Lingkungan virtual Python (`Python 3.11`) dikelola menggunakan **`uv`** di masing-masing folder modul:
   - **Pipa Data (`pipeline/`):** `uv run python -m ingestion.run_ingestion`, `uv run dbt build --profiles-dir .` (di `pipeline/dbt`), dan `uv run python sync_to_postgres.py`.
   - **Backend (`backend/`, port `8000`):** `uv run uvicorn app.main:app --reload --port 8000` (uji otomatis: `uv run pytest -q`).
   - **Frontend (`frontend/`, port `3000`):** `npm run dev` (uji otomatis: `npm test -- --run` dan `npm run build`).
