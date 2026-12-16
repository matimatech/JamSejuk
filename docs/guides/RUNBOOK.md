# Panduan Operasional & Runbook Pengembang (`RUNBOOK.md`)

Dokumen ini merinci langkah praktis menjalankan **JamSejuk** secara lokal (baik tanpa Docker maupun dengan Docker), mengelola jadwal pipa data per jam di GitHub Actions, memantau kesehatan layanan, serta menangani gangguan operasional di lingkungan *free tier*.

---

## 1. Menjalankan JamSejuk di Komputer Lokal

JamSejuk menyediakan dua cara menjalankan seluruh lapisan aplikasi secara *end-to-end*:

| Mode Eksekusi | Kapan Digunakan | Penyimpanan Saji (`OLTP`) | Prasyarat Mesin |
| :--- | :--- | :--- | :--- |
| **Mode A: Lokal Tanpa Docker** | Belajar rekayasa data harian, pengembangan cepat di laptop Windows/macOS/Linux saat Docker mati | `SQLite` lokal (`pipeline/data/jamsejuk_serving_local.sqlite3`) | `uv` (`Python 3.11`) + `Node.js v22` |
| **Mode B: Docker Compose** | Uji kemiripan produksi penuh sebelum rilis ke server *cloud* | `PostgreSQL 16` (`jamsejuk_serving`) | `Docker Desktop` / `Docker Engine` |

### Mode A: Langkah Cepat di Windows PowerShell (Tanpa Docker)

1. **Siapkan berkas `.env` (opsional untuk mulai cepat):**
   ```powershell
   Copy-Item .env.example .env
   ```
   *Catatan:* Bila `OPENAQ_API_KEY` dibiarkan kosong, pipa data otomatis berjalan dalam mode *graceful fallback* menggunakan cuaca dan kualitas udara dari `Open-Meteo`.

2. **Jalankan pipa data (`Ingestion -> DuckDB/dbt -> Sync SQLite`):**
   ```powershell
   cd C:\Users\LENOVO\sandbox\portfolio\JamSejuk\pipeline
   uv sync --python 3.11
   uv run python -m ingestion.run_ingestion
   cd dbt
   uv run dbt build --profiles-dir .
   cd ..
   uv run python sync_to_postgres.py
   ```

3. **Nyalakan server API `FastAPI` (Terminal 1, port `8000`):**
   ```powershell
   cd C:\Users\LENOVO\sandbox\portfolio\JamSejuk\backend
   uv sync --python 3.11
   uv run uvicorn app.main:app --reload --port 8000
   ```
   Periksa kesehatan server di `http://localhost:8000/api/v1/health` atau dokumentasi interaktif di `http://localhost:8000/docs`.

4. **Nyalakan aplikasi web `Next.js` (Terminal 2, port `3000`):**
   ```powershell
   cd C:\Users\LENOVO\sandbox\portfolio\JamSejuk\frontend
   npm install
   npm run dev
   ```
   Buka `http://localhost:3000` (beranda) atau `http://localhost:3000/kota/jakarta` (halaman SEO kota).

### Mode B: Langkah Kontainer Penuh (`Docker Compose`)

1. Pastikan layanan `Docker Desktop` aktif, lalu jalankan database `PostgreSQL` dan `FastAPI`:
   ```powershell
   docker compose up -d --build postgres backend
   ```
2. Isi tabel saji `PostgreSQL` dengan menjalankan pipa data dari folder `pipeline/`:
   ```powershell
   $env:DATABASE_URL="postgresql://jamsejuk:jamsejuk_local_dev@localhost:5432/jamsejuk_serving"
   $env:JAMSEJUK_CACHE_TOKEN="jamsejuk_dev_cache_token_local_only_32c"
   cd pipeline
   uv run python -m ingestion.run_ingestion
   cd dbt; uv run dbt build --profiles-dir .; cd ..
   uv run python sync_to_postgres.py
   ```
3. Untuk menyalakan antarmuka `Next.js` di dalam kontainer sekaligus (`port 3000`):
   ```powershell
   docker compose --profile fullstack up -d --build
   ```

---

## 2. Alur Operasional Pipa Data Per Jam (`GitHub Actions`)

Jadwal pembaruan otomatis dikelola oleh [`.github/workflows/hourly_pipeline.yml`](../../.github/workflows/hourly_pipeline.yml) setiap jam pada menit ke-5 (`5 * * * *` UTC).

```mermaid
flowchart LR
    A["1. feedback_puller.py\n(Tarik Incremental Feedback)"] --> B["2. run_ingestion.py\n(Open-Meteo + OpenAQ v3)"]
    B --> C["3. dbt build\n(70+ Uji Mutu Star Schema)"]
    C --> D["4. sync_to_postgres.py\n(Transaksi Tunggal BEGIN..COMMIT)"]
    D --> E["5. POST /internal/cache/warm\n(Segarkan TTLCache FastAPI)"]
```

### Variabel *Repository Secrets* yang Diperlukan di Produksi

| Nama Secret | Wajib? | Kegunaan Operasional |
| :--- | :--- | :--- |
| `DATABASE_URL` | Wajib (Produksi) | String koneksi `postgresql://...` menuju database saji (`Neon` / `Supabase` / VPS). |
| `OPENAQ_API_KEY` | Disarankan | Kunci API gratis `OpenAQ v3` untuk membaca sensor fisik darat (`sensor_fisik`). Bila kosong, beralih ke `Open-Meteo`. |
| `FASTAPI_INTERNAL_BASE_URL` | Disarankan | URL dasar layanan `FastAPI` produksi (misal `https://api.jamsejuk.id`) untuk pemanasan cache pasca-sinkronisasi. |
| `JAMSEJUK_CACHE_TOKEN` | Wajib | Token rahasia minimal 32 karakter yang cocok dengan header `X-JamSejuk-Token` pada `FastAPI`. |

---

## 3. Pemantauan Kesehatan & Ambang Kesegaran Data (*SLA*)

Endpoint `GET /api/v1/health` mengembalikan indikator operasional utama:
- `status`: `"ok"` bila koneksi database sehat, atau `"degraded"` bila penyimpanan gagal diakses.
- `storage_backend`: `"postgresql"` atau `"sqlite"` (menunjukkan driver penyimpanan yang aktif).
- `cache_entries`: jumlah respons yang sedang tersimpan di `TTLCache` RAM.
- `pipeline_age_minutes`: selisih menit sejak `pipeline_updated_at_utc` terakhir.

### Perilaku Perlindungan Kesegaran Otomatis di Antarmuka

| Usia Data (`age_minutes`) | Status `freshness.status` | Respons Sistem & Tampilan Pengguna |
| :--- | :--- | :--- |
| **`< 120` menit (`< 2 jam`)** | `fresh` | Tampilan normal berwarna hijau/amber/merah tenang sesuai kondisi cuaca dan kualitas udara. |
| **`120 - 360` menit (`2 - 6 jam`)** | `stale_warning` | Tetap menampilkan rekomendasi disertai pita peringatan kuning bahwa pembaruan terakhir sedang terlambat. |
| **`> 360` menit (`> 6 jam`)** | `stale_critical` | Mengaktifkan kartu pelindung aman: menyembunyikan angka skor lama serta menonaktifkan tombol *feedback* agar pengguna tidak salah mengambil keputusan. |

---

## 4. Prosedur Penanganan Insiden (*Troubleshooting Playbook*)

1. **API `OpenAQ v3` mengembalikan `HTTP 429` / `5xx` atau kehabisan kuota:**
   - **Dampak:** Tidak menghentikan pipa. Klien `openaq_client.py` membaca header `x-ratelimit-remaining`, melakukan *exponential backoff*, dan bila tetap gagal otomatis menggunakan kolom `COALESCE` dari `Open-Meteo` (`data_source.type = "estimasi_model"`, `fallback_active = true`).
   - **Tindakan:** Periksa log langkah `Run dlt hourly ingestion`; pastikan kuota kunci API tidak dipakai bersama proses luar.

2. **Stasiun sensor fisik darat macet pada angka yang sama (*frozen sensor*):**
   - **Dampak:** Gerbang mutu ke-3 di `fact_city_hourly_env.sql` (`STDDEV_SAMP(pm25) > 0` dalam 6 jam terakhir) otomatis mendiskualifikasi sensor tersebut dan beralih ke estimasi area `Open-Meteo`.
   - **Tindakan:** Tidak perlu intervensi manual; sensor akan otomatis dipakai kembali begitu nilainya kembali bergerak wajar dalam rentang `0.5 - 900.0 µg/m³`.

3. **Langkah `dbt build` gagal pada salah satu `dbt test`:**
   - **Dampak:** Langkah `sync_to_postgres.py` tidak akan dieksekusi oleh workflow. Database saji tetap memegang data bersih dari jam sebelumnya (dilindungi oleh mekanisme `stale_warning` dan `stale_critical`).
   - **Tindakan:** Jalankan `uv run dbt test --profiles-dir .` secara lokal di `pipeline/dbt/` untuk melihat baris anomali yang memicu kegagalan uji mutu.

4. **Menjaga kapasitas PostgreSQL tetap `< 50 MB` di *free tier*:**
   - Setiap eksekusi `sync_to_postgres.py` otomatis memangkas baris `gold_hourly_scores` yang berusia lebih dari `24 jam` ke belakang (`stabil < 5 MB`).
   - Jika tabel `app_user_feedback` telah mengumpulkan puluhan ribu baris setelah berbulan-bulan berjalan, pastikan `uv run python -m ingestion.feedback_puller` telah menyalin data terbaru ke `Parquet Bronze` (`pipeline/data/bronze/user_feedback/`), lalu arsipkan baris berusia `> 90 hari`.

---

## 5. Daftar Periksa Pengujian Pra-Rilis (`CI Gate`)

Jalankan keempat pemeriksaan berikut (identik dengan [`.github/workflows/ci_checks.yml`](../../.github/workflows/ci_checks.yml)) sebelum menggabungkan perubahan ke cabang utama:

```powershell
# 1. Uji unit & kontrak endpoint FastAPI
cd C:\Users\LENOVO\sandbox\portfolio\JamSejuk\backend
uv run pytest -q

# 2. Uji 11 Golden Test Vectors & gerbang mutu pipa data
cd C:\Users\LENOVO\sandbox\portfolio\JamSejuk\pipeline
uv run pytest -q
cd dbt; uv run dbt test --profiles-dir .; cd ..

# 3. Pemeriksaan tipe TypeScript ketat, uji Vitest, & kompilasi produksi Next.js
cd C:\Users\LENOVO\sandbox\portfolio\JamSejuk\frontend
npx tsc --noEmit
npm test -- --run
npm run build
```
