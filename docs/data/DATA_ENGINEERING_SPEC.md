# Spesifikasi Teknis Data Engineering & Kamus Data (`DATA_ENGINEERING_SPEC.md`)

- **Produk:** JamSejuk (*"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*)
- **Versi Dokumen:** `1.0.0` (Fase 1 - *Docs-First Gate*)
- **Status Dokumen:** Terkunci untuk Implementasi Fase 2 (`pipeline/`)
- **Pemilik Dokumen:** Data Engineer
- **Acuan Lintas Dokumen:**
  - `docs/product/PRD.md` (`FR-01` s.d. `FR-07`, `NFR-03` s.d. `NFR-05`, `EC-01` s.d. `EC-06`, `AC-02` s.d. `AC-05`)
  - `docs/architecture/ARCHITECTURE.md` (Batas OLAP vs OLTP, ADR-001, ADR-003)
  - `docs/architecture/API_CONTRACT.md` & `backend/migrations/001_init_serving.sql` (Kontrak 1:1 Tabel `PostgreSQL`)
  - `docs/product/SCORING_METHODOLOGY.md` (Rumus Sub-Skor, Bobot 3 Aktivitas, *Safety Cap*, & Aturan Kalimat Alasan)

---

## 1. Tujuan & Prinsip Desain Pipa Data (`pipeline/`)

Modul `pipeline/` adalah **pemilik tunggal seluruh logika rekayasa data dan perhitungan keputusan** pada JamSejuk. Sesuai batas sistem `ARCHITECTURE.md`, backend `FastAPI` tidak pernah memanggil API cuaca/polusi eksternal dan tidak pernah menghitung ulang rumus skor saat pengunjung membuka halaman.

Lima prinsip utama pipa data JamSejuk:
1. **Idempotent dari Hulu ke Hilir:** Menjalankan ulang `make ingest`, `make transform`, atau `make sync` beberapa kali pada jam yang sama menghasilkan baris akhir yang identik tanpa penggandaan data.
2. **Tahan Gangguan Sensor & Ramah Pembelajar (*Graceful Fallback*):** Ketiadaan `OPENAQ_API_KEY` (saat belajar lokal hari pertama) maupun padamnya stasiun fisik `OpenAQ` di kota tertentu tidak pernah menghentikan pipa; sistem beralih mulus ke estimasi model `Open-Meteo` dengan pelabelan sumber yang jujur.
3. **Standarisasi Waktu Kanonik UTC di Hulu, Konversi Zona Kota di Hilir:** Seluruh data mentah ditarik dan disimpan dalam `UTC` (`TIMESTAMPTZ`), lalu dikonversi secara deterministik ke zona waktu IANA kota tujuan (`Asia/Jakarta` / `WIB`, `Asia/Makassar` / `WITA`, `Asia/Jayapura` / `WIT`) di lapisan `Silver` dan `Gold`.
4. **Pemisahan Danau Analitik (`Parquet + DuckDB`) dari Kasir Saji (`PostgreSQL < 50 MB`):** Histori panjang disimpan murah dalam berkas kolom `Parquet`, sementara `PostgreSQL` hanya menampung jendela aktif 48 jam dan tabel umpan balik pengguna.
5. **Gerbang Kualitas Otomatis (*Fail-Fast Before Sync*):** Sinkronisasi ke `PostgreSQL` hanya boleh dieksekusi setelah `dbt build` (termasuk seluruh `dbt test`) lulus tanpa satu pun pelanggaran skema atau rentang nilai.

---

## 2. Kontrak Penarikan Data Hulu (`Python 3.11` + `dlt` + `Pydantic`)

Titik masuk eksekusi sesuai `Makefile` adalah `pipeline/ingestion/run_ingestion.py` (`cd pipeline && uv run python -m ingestion.run_ingestion`). Penarikan dijalankan setiap jam (menit ke-`02` UTC melalui *GitHub Actions Cron* atau perintah lokal).

### 2.1 Spesifikasi Sumber API Eksternal

#### A. Open-Meteo Weather Forecast API (Tanpa API Key)
- **Base Endpoint:** `GET https://api.open-meteo.com/v1/forecast`
- **Autentikasi:** Tidak memerlukan kunci API (lisensi gratis non-komersial `CC BY 4.0`, batas wajar `10.000` panggilan/hari).
- **Parameter Kueri Wajib:**
  - `latitude` & `longitude`: koordinat WGS84 pusat kota dari `cities_v1.csv` (mendukung *batching* 9 kota atau pemanggilan berurutan ringan: `9 panggilan/jam = 216 panggilan/hari`).
  - `hourly`: `temperature_2m,apparent_temperature,precipitation_probability,precipitation,uv_index,wind_speed_10m`
  - `wind_speed_unit`: `kmh`
  - `past_days`: `1` (menyediakan histori 24 jam ke belakang untuk fungsi tren `LAG` 3 jam)
  - `forecast_days`: `3` (menjamin ketersediaan horison penuh `hari_ini` dan `besok` lintas zona `WIB`/`WITA`/`WIT`)
  - `timezone`: `UTC` (wajib agar kunci `hour_slot_utc` bebas ambiguitas)

#### B. Open-Meteo Air Quality API (Tanpa API Key - Jaring Pengaman 24/7)
- **Base Endpoint:** `GET https://air-quality-api.open-meteo.com/v1/air-quality`
- **Autentikasi:** Tidak memerlukan kunci API (`9 panggilan/jam = 216 panggilan/hari`; total gabungan Open-Meteo hanya `432 panggilan/hari` atau `< 4,5%` kuota harian).
- **Parameter Kueri Wajib:**
  - `latitude` & `longitude`: koordinat WGS84 pusat kota dari `cities_v1.csv`
  - `hourly`: `pm2_5,pm10,us_aqi`
  - `past_days`: `1`
  - `forecast_days`: `3`
  - `timezone`: `UTC`

#### C. OpenAQ API v3 (Sensor Fisik Darat - Dengan Mode *Graceful Fallback*)
- **Base Endpoint:**
  1. Penemuan stasiun per kota: `GET https://api.openaq.org/v3/locations`
     - Query: `coordinates={latitude},{longitude}&radius=25000&parameters_id=2&limit=25`
     - Catatan: `parameters_id=2` adalah pengenal resmi `PM2.5` (`µg/m³`) di OpenAQ v3; `radius=25000` meter (`25 km`) adalah batas maksimum resmi endpoint lokasi OpenAQ v3.
  2. Bacaan jam terbaru sensor: `GET https://api.openaq.org/v3/sensors/{sensors_id}/hours`
     - Query: `datetime_from={utc_now_minus_12h}&limit=24` (menarik deret jam 12 jam terakhir agar perhitungan simpangan baku 6 jam `STDDEV` untuk deteksi sensor membeku langsung dapat dihitung sejak tarikan pertama).
- **Autentikasi:** Header HTTP `X-API-Key: ${OPENAQ_API_KEY}`.
- **Mode *Graceful Fallback* Saat `OPENAQ_API_KEY` Kosong atau Gagal Total:**
  - Jika variabel lingkungan `OPENAQ_API_KEY` kosong/tidak disetel (umum saat pembelajar menjalankan proyek lokal hari pertama), modul `run_ingestion.py` **dilarang berhenti dengan galat (`exit 1`)**.
  - Modul mencatat log terstruktur `LEVEL=WARNING event=openaq_skipped_missing_key`, menulis berkas penanda skema kosong bertipe kolom sah pada `bronze/openaq_sensors/`, dan melanjutkan proses sehingga `dbt build` otomatis mengaktifkan `estimasi_model` (`fallback_active = TRUE`) untuk seluruh 9 kota.
  - Perilaku serupa berlaku apabila server `api.openaq.org` mengalami gangguan global (`5xx` setelah seluruh *retry* habis): data `Open-Meteo` tetap masuk, dan `dbt` jatuh dengan aman ke `Open-Meteo`.

### 2.2 Aturan *Rate-Limit*, *Timeout*, *Retry*, & Validasi `Pydantic`

| Parameter Ketahanan | Ketentuan Teknis di `pipeline/ingestion/` |
| :--- | :--- |
| **HTTP Client & Timeout** | `httpx` dengan `connect_timeout = 5.0s`, `read_timeout = 15.0s`, dan header `User-Agent: JamSejuk-DataPipeline/1.0 (Educational Non-Commercial)`. |
| **Kepatuhan Kuota OpenAQ v3** | Batas akun gratis: `60 req/menit` dan `2.000 req/jam`. Klien membaca header respons `x-ratelimit-remaining` dan `x-ratelimit-reset`; bila sisa kuota menit `< 5`, proses tidur otomatis (`time.sleep`) sebanyak nilai detik pada `x-ratelimit-reset` sebelum lanjut. |
| **Strategi Retry & Backoff** | Maksimal `3` percobaan ulang (*exponential backoff* `2s -> 4s -> 8s` + *jitter* acak `0-500 ms`) khusus untuk galat jaringan sementara, HTTP `429 Too Many Requests`, dan HTTP `500/502/503/504`. Galat `401/403` pada OpenAQ langsung memicu mode *graceful fallback* tanpa *retry* sia-sia. |
| **Gerbang Validasi Hulu (`Pydantic v2`)** | Setiap payload JSON divalidasi oleh model `Pydantic` sebelum diserahkan ke `dlt`: menolak baris dengan `hour_slot_utc` tidak valid, koordinat di luar bumi (`lat` di luar `-90..90`), atau tipe non-numerik pada metrik wajib Open-Meteo. Nilai `null` atau angka ekstrem dari sensor OpenAQ **tetap diloloskan ke `Bronze`** (sebagai bukti arsip mentah) untuk disaring dan dicatat di lapisan `Silver` oleh 4 gerbang uji mutu `dbt`. |

### 2.3 Struktur Partisi `Parquet` Lapisan `Bronze` & Kunci *Idempotency*

Data mentah disimpan menggunakan `dlt` (destinasi `filesystem` berformat `Parquet` dengan kompresi `zstd` atau `snappy`) di bawah `pipeline/data/bronze/` (diabaikan oleh `.gitignore` agar repositori tetap bersih):

```text
pipeline/data/
├── jamsejuk_warehouse.duckdb                 # File database analitik DuckDB (Silver & Gold)
└── bronze/
    ├── openmeteo_weather/
    │   └── ingest_date=YYYY-MM-DD/
    │       └── city_slug={slug}_weather.parquet
    ├── openmeteo_air/
    │   └── ingest_date=YYYY-MM-DD/
    │       └── city_slug={slug}_air.parquet
    ├── openaq_sensors/
    │   └── ingest_date=YYYY-MM-DD/
    │       └── openaq_hourly.parquet
    └── user_feedback/
        └── ingest_date=YYYY-MM-DD/
            └── feedback_incremental.parquet
```

- **Kunci *Idempotency* (Anti-Duplikat):**
  1. `openmeteo_weather`: `(city_slug, hour_slot_utc)` dengan disposisi tulis *replace/merge per tanggal tarikan* dan deduplikasi `QUALIFY ROW_NUMBER() OVER (PARTITION BY city_slug, hour_slot_utc ORDER BY ingested_at_utc DESC) = 1` pada *view* staging `dbt`, sehingga hanya prakiraan paling segar yang dipakai.
  2. `openmeteo_air`: `(city_slug, hour_slot_utc)` dengan aturan deduplikasi terbaru yang sama.
  3. `openaq_sensors`: `(city_slug, location_id, sensor_id, hour_slot_utc)` dideduplikasi berdasarkan `ingested_at_utc DESC`.
  4. `user_feedback`: `(feedback_id)` selaras dengan kunci utama `app_user_feedback` di PostgreSQL.

---

## 3. Tabel Referensi Baku 9 Kota V1 & Mode Aktivitas (`dbt seeds`)

Kedua tabel referensi statis disimpan sebagai berkas CSV terkelola Git di `pipeline/dbt/seeds/` dan dimuat ke `DuckDB` melalui `dbt seed` (bagian otomatis dari `dbt build`).

### 3.1 Seed `cities_v1.csv` (9 Kota Lintas `WIB`, `WITA`, `WIT`)

Titik koordinat ditetapkan di pusat aktivitas warga tiap kota dengan radius pencarian stasiun sensor darat seragam `25.000 meter` (`25 km`):

| `city_slug` | `city_name` | `province` | `latitude` | `longitude` | `timezone` | `tz_label` | `search_radius_km` | `display_order` |
| :--- | :--- | :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| `jakarta` | Jakarta | DKI Jakarta | `-6.2088` | `106.8456` | `Asia/Jakarta` | `WIB` | `25.0` | `1` |
| `bandung` | Bandung | Jawa Barat | `-6.9175` | `107.6191` | `Asia/Jakarta` | `WIB` | `25.0` | `2` |
| `surabaya` | Surabaya | Jawa Timur | `-7.2575` | `112.7521` | `Asia/Jakarta` | `WIB` | `25.0` | `3` |
| `yogyakarta` | Yogyakarta | DI Yogyakarta | `-7.7956` | `110.3695` | `Asia/Jakarta` | `WIB` | `25.0` | `4` |
| `semarang` | Semarang | Jawa Tengah | `-6.9667` | `110.4167` | `Asia/Jakarta` | `WIB` | `25.0` | `5` |
| `medan` | Medan | Sumatera Utara | `3.5952` | `98.6722` | `Asia/Jakarta` | `WIB` | `25.0` | `6` |
| `denpasar` | Denpasar | Bali | `-8.6705` | `115.2126` | `Asia/Makassar` | `WITA` | `25.0` | `7` |
| `makassar` | Makassar | Sulawesi Selatan | `-5.1477` | `119.4327` | `Asia/Makassar` | `WITA` | `25.0` | `8` |
| `jayapura` | Jayapura | Papua | `-2.5337` | `140.7181` | `Asia/Jayapura` | `WIT` | `25.0` | `9` |

### 3.2 Seed `activities_v1.csv` (3 Mode Aktivitas Baku)

Menyimpan bobot variabel (jumlah wajib `= 1.00`) dan ambang pengaman ekstrem (*safety cap*) sesuai `PRD.md` Bagian 3.2 dan `docs/product/SCORING_METHODOLOGY.md`:

| `activity` | `activity_label` | `w_air` | `w_temp` | `w_rain` | `w_uv` | `w_wind` | `cap_rain_prob_pct` | `cap_rain_max_score` | `cap_us_aqi` | `cap_aqi_max_score` | `cap_wind_kmh` | `cap_wind_max_score` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `olahraga_lari` | Olahraga / Lari | `0.35` | `0.30` | `0.20` | `0.10` | `0.05` | `70` | `35` | `155` | `30` | `NULL` | `NULL` |
| `komuter_motor` | Komuter Motor | `0.15` | `0.15` | `0.45` | `0.05` | `0.20` | `70` | `35` | `NULL` | `NULL` | `35.0` | `35` |
| `santai_keluarga` | Santai / Keluarga | `0.30` | `0.25` | `0.25` | `0.15` | `0.05` | `70` | `35` | `155` | `30` | `NULL` | `NULL` |

---

## 4. Arsitektur Transformasi `DuckDB` + `dbt Core` (`jamsejuk_dbt`)

Proyek `dbt` terletak di `pipeline/dbt/` dengan nama paket `jamsejuk_dbt` dan membaca berkas database dari variabel lingkungan `DUCKDB_PATH` (`./pipeline/data/jamsejuk_warehouse.duckdb`).

### 4.1 Tata Letak Folder Modul `pipeline/`

```text
pipeline/
├── pyproject.toml                           # Dependensi OLAP: dlt[parquet], duckdb, dbt-core, dbt-duckdb, httpx, pydantic, psycopg[binary]
├── ingestion/
│   ├── __init__.py
│   ├── config.py                            # Pembacaan env, path Parquet, & konstanta kuota
│   ├── schemas.py                           # Kontrak validasi Pydantic v2 untuk payload API
│   ├── openmeteo_client.py                  # Penarik cuaca & model polusi 9 kota
│   ├── openaq_client.py                     # Penarik sensor fisik v3 + graceful fallback tanpa key
│   ├── feedback_puller.py                   # Penarik inkremental harian app_user_feedback (siklus V2)
│   └── run_ingestion.py                     # Titik masuk: make ingest
├── dbt/
│   ├── dbt_project.yml                      # Nama proyek: jamsejuk_dbt
│   ├── profiles.yml                         # Target DuckDB membaca env_var('DUCKDB_PATH')
│   ├── seeds/
│   │   ├── cities_v1.csv                    # 9 kota V1 lintas WIB/WITA/WIT
│   │   └── activities_v1.csv                # 3 mode aktivitas & bobot rumus skor
│   ├── models/
│   │   ├── bronze/                          # View eksternal pembaca Parquet + deduplikasi terbaru
│   │   │   ├── stg_openmeteo_weather.sql
│   │   │   ├── stg_openmeteo_air.sql
│   │   │   ├── stg_openaq_sensors.sql
│   │   │   ├── stg_user_feedback.sql
│   │   │   └── bronze_schema.yml
│   │   ├── silver/                          # Star Schema bersih, 4 gerbang DQ, & COALESCE fallback
│   │   │   ├── dim_cities.sql
│   │   │   ├── dim_activities.sql
│   │   │   ├── dim_sensors.sql
│   │   │   ├── fact_city_hourly_env.sql
│   │   │   └── silver_schema.yml
│   │   └── gold/                            # Tabel matang 1:1 dengan PostgreSQL 001_init_serving.sql
│   │       ├── gold_cities.sql
│   │       ├── gold_hourly_scores.sql
│   │       ├── gold_daily_decisions.sql
│   │       └── gold_schema.yml
│   └── tests/                               # Singular SQL data quality tests
│       ├── assert_active_window_bounds.sql
│       ├── assert_no_ideal_has_empty_best_windows.sql
│       └── assert_sensor_fisik_passes_all_four_gates.sql
└── sync_to_postgres.py                      # Upsert atomik Gold -> PostgreSQL + pemicu cache warm FastAPI
```

### 4.2 Diagram Silsilah Data (*dbt Data Lineage*)

```mermaid
flowchart LR
    subgraph Seeds["Seeds (CSV Baku)"]
        SD1["cities_v1.csv"]
        SD2["activities_v1.csv"]
    end

    subgraph Parquet["Parquet Lake (Bronze Files)"]
        PQ1["openmeteo_weather/*.parquet"]
        PQ2["openmeteo_air/*.parquet"]
        PQ3["openaq_sensors/*.parquet"]
        PQ4["user_feedback/*.parquet"]
    end

    subgraph Bronze["dbt Bronze (Views)"]
        B1["stg_openmeteo_weather"]
        B2["stg_openmeteo_air"]
        B3["stg_openaq_sensors"]
        B4["stg_user_feedback"]
    end

    subgraph Silver["dbt Silver (Star Schema Tables)"]
        D1["dim_cities"]
        D2["dim_activities"]
        D3["dim_sensors (4 DQ Gates)"]
        F1["fact_city_hourly_env (Hybrid Fallback)"]
    end

    subgraph Gold["dbt Gold (Tables 1:1 PostgreSQL)"]
        G1["gold_cities"]
        G2["gold_hourly_scores"]
        G3["gold_daily_decisions"]
    end

    PQ1 --> B1
    PQ2 --> B2
    PQ3 --> B3
    PQ4 --> B4

    SD1 --> D1
    SD2 --> D2
    B3 --> D3
    D1 --> D3

    D1 --> F1
    D3 --> F1
    B1 --> F1
    B2 --> F1
    B3 --> F1

    D1 --> G1
    D3 --> G1
    F1 --> G2
    D2 --> G2
    G2 --> G3
    G1 --> G3
```

### 4.3 Kamus Data Lengkap per Lapisan (*Data Dictionary*)

#### A. Lapisan `Bronze` (Staging Views di atas Parquet)

1. **`stg_openmeteo_weather`** *(Materialisasi: `view`, Kunci Unik: `city_slug, hour_slot_utc`)*
   - `city_slug` (`VARCHAR`, NOT NULL): kode kota sesuai `cities_v1`.
   - `hour_slot_utc` (`TIMESTAMPTZ`, NOT NULL): jam pengamatan/prakiraan dalam UTC bulat (`YYYY-MM-DD HH:00:00+00`).
   - `temp_c` (`DOUBLE`, NOT NULL): dari `temperature_2m` (`°C`).
   - `apparent_temp_c` (`DOUBLE`, NOT NULL): dari `apparent_temperature` (`°C`).
   - `rain_prob_pct` (`SMALLINT`, NOT NULL): dari `precipitation_probability` (`0..100`).
   - `precip_mm` (`DOUBLE`, NOT NULL): dari `precipitation` (`mm`, default `0.0`).
   - `uv_index` (`DOUBLE`, NOT NULL): dari `uv_index` (`>= 0.0`).
   - `wind_kmh` (`DOUBLE`, NOT NULL): dari `wind_speed_10m` (`km/jam`).
   - `ingested_at_utc` (`TIMESTAMPTZ`, NOT NULL): waktu penarikan pipa.

2. **`stg_openmeteo_air`** *(Materialisasi: `view`, Kunci Unik: `city_slug, hour_slot_utc`)*
   - `city_slug` (`VARCHAR`, NOT NULL)
   - `hour_slot_utc` (`TIMESTAMPTZ`, NOT NULL)
   - `model_pm25_ugm3` (`DOUBLE`, NOT NULL): dari `pm2_5` (`µg/m³`).
   - `model_pm10_ugm3` (`DOUBLE`): dari `pm10` (`µg/m³`).
   - `model_us_aqi` (`SMALLINT`, NOT NULL): dari `us_aqi` (`0..500`).
   - `ingested_at_utc` (`TIMESTAMPTZ`, NOT NULL)

3. **`stg_openaq_sensors`** *(Materialisasi: `view`, Kunci Unik: `city_slug, sensor_id, hour_slot_utc`)*
   - `city_slug` (`VARCHAR`, NOT NULL)
   - `location_id` (`BIGINT`, NOT NULL): ID stasiun OpenAQ v3.
   - `sensor_id` (`BIGINT`, NOT NULL): ID sensor `PM2.5` OpenAQ v3.
   - `station_name` (`VARCHAR`, NOT NULL)
   - `provider_name` (`VARCHAR`, NOT NULL)
   - `station_lat` (`DOUBLE`, NOT NULL)
   - `station_lon` (`DOUBLE`, NOT NULL)
   - `distance_m` (`DOUBLE`, NOT NULL): jarak stasiun ke pusat kota dalam meter.
   - `hour_slot_utc` (`TIMESTAMPTZ`, NOT NULL): jam pengukuran sensor dalam UTC.
   - `measured_at_utc` (`TIMESTAMPTZ`, NOT NULL): waktu kirim terakhir (`datetimeLast.utc` / timestamp jam bacaan).
   - `raw_pm25_ugm3` (`DOUBLE`): nilai mentah `PM2.5` sebelum disaring gerbang mutu.
   - `ingested_at_utc` (`TIMESTAMPTZ`, NOT NULL)

4. **`stg_user_feedback`** *(Materialisasi: `view`, Kunci Unik: `feedback_id`)*
   - Salinan 1:1 kolom tabel `app_user_feedback` (`feedback_id`, `city_slug`, `activity`, `hour_slot_utc`, `is_comfortable`, `displayed_score`, `data_source_type`, `anon_client_id`, `created_at_utc`) untuk analisis kalibrasi skor V2.

---

#### B. Lapisan `Silver` (Star Schema di `DuckDB`, Materialisasi: `table`)

1. **`dim_cities`** *(Kunci Utama: `city_slug`)*
   - Memuat seluruh kolom `cities_v1.csv` ditambah `utc_offset_hours` (`7` untuk `WIB`, `8` untuk `WITA`, `9` untuk `WIT`) untuk mempermudah audit konversi waktu lokal di DuckDB.

2. **`dim_activities`** *(Kunci Utama: `activity`)*
   - Memuat seluruh kolom `activities_v1.csv` dan memvalidasi bahwa `w_air + w_temp + w_rain + w_uv + w_wind = 1.00`.

3. **`dim_sensors`** *(Kunci Utama: `city_slug, sensor_id`)*
   - Mengevaluasi status kesehatan terkini setiap sensor fisik `OpenAQ` per kota pada saat pipa dijalankan (`pipeline_run_utc`):
     - `city_slug` (`VARCHAR`), `location_id` (`BIGINT`), `sensor_id` (`BIGINT`), `station_name` (`VARCHAR`), `provider_name` (`VARCHAR`)
     - `distance_km` (`DOUBLE`): jarak Haversine ke pusat kota (`km`).
     - `latest_measured_at_utc` (`TIMESTAMPTZ`), `latest_pm25_ugm3` (`DOUBLE`), `rolling_6h_obs_count` (`INTEGER`), `rolling_6h_stddev` (`DOUBLE`).
     - `pass_gate_freshness` (`BOOLEAN`): `age <= 3 jam`.
     - `pass_gate_range` (`BOOLEAN`): `0.5 <= latest_pm25_ugm3 <= 900.0`.
     - `pass_gate_unfrozen` (`BOOLEAN`): tidak membeku dalam 6 jam terakhir.
     - `pass_gate_radius` (`BOOLEAN`): `distance_km <= 25.0`.
     - `is_healthy_sensor` (`BOOLEAN`): `TRUE` hanya jika keempat gerbang bernilai `TRUE`.

4. **`fact_city_hourly_env`** *(Tabel Fakta Pusat Star Schema - Kunci Utama: `city_slug, hour_slot_utc`)*
   - Menggabungkan kondisi cuaca per jam, kualitas udara final hasil *hybrid fallback*, dan konversi waktu lokal kota tujuan untuk jendela `[H-6 jam s.d. H+54 jam]`:

| Nama Kolom | Tipe DuckDB | Aturan Pembentukan & Sumber |
| :--- | :--- | :--- |
| `city_slug` | `VARCHAR` | Foreign key ke `dim_cities.city_slug`. |
| `hour_slot_utc` | `TIMESTAMPTZ` | Slot jam kanonik UTC. |
| `local_ts` | `TIMESTAMP` | `timezone(dim_cities.timezone, hour_slot_utc)` (waktu lokal tanpa offset). |
| `local_date` | `DATE` | `CAST(local_ts AS DATE)` pada zona waktu resmi kota. |
| `local_hour_int` | `SMALLINT` | `EXTRACT(HOUR FROM local_ts)` (`0..23`). |
| `hour_local_label` | `VARCHAR(5)` | ` strftime(local_ts, '%H:%M')` (contoh: `'16:00'`). |
| `is_active_window` | `BOOLEAN` | `local_hour_int BETWEEN 5 AND 20` (jam mulai `05:00` s.d. `20:00` sehingga slot aktivitas berakhir maksimal pukul `21:00` lokal). |
| `sensor_pm25_ugm3` | `DOUBLE` | Rata-rata terbobot jarak terbalik (*inverse-distance weighted* / median) dari stasiun dengan `is_healthy_sensor = TRUE` pada jam pengamatan berjalan/terkini (berlaku untuk jam berjalan hingga `+2 jam` prakiraan pendek; `NULL` untuk jam prakiraan jauh atau bila tidak ada sensor sehat). |
| `model_pm25_ugm3` | `DOUBLE` | Nilai `pm2_5` dari `stg_openmeteo_air`. |
| `pm25_ugm3` | `NUMERIC(6,2)` | `ROUND(COALESCE(sensor_pm25_ugm3, model_pm25_ugm3), 2)`. |
| `us_aqi` | `SMALLINT` | Jika `sensor_pm25_ugm3 IS NOT NULL`, dihitung dari `sensor_pm25_ugm3` memakai rumus interpolasi linier baku **US EPA PM2.5 Breakpoints** (`0..500`); jika `NULL`, memakai `stg_openmeteo_air.model_us_aqi`. |
| `data_source_type` | `VARCHAR(24)` | `'sensor_fisik'` jika `sensor_pm25_ugm3 IS NOT NULL`, selain itu `'estimasi_model'`. |
| `temp_c` | `NUMERIC(4,1)` | Suhu udara `2m` (`°C`). |
| `apparent_temp_c` | `NUMERIC(4,1)` | Suhu terasa di kulit (`°C`). |
| `rain_prob_pct` | `SMALLINT` | Peluang hujan (`0..100`). |
| `precip_mm` | `NUMERIC(5,2)` | Curah hujan (`mm/jam`). |
| `uv_index` | `NUMERIC(4,1)` | Indeks sinar UV. |
| `wind_kmh` | `NUMERIC(5,1)` | Kecepatan angin `10m` (`km/jam`). |
| `apparent_temp_3h_ago` | `NUMERIC(4,1)` | `LAG(apparent_temp_c, 3) OVER (PARTITION BY city_slug ORDER BY hour_slot_utc)` untuk deteksi tren teduh `>= 15%`. |
| `pm25_3h_ago` | `NUMERIC(6,2)` | `LAG(pm25_ugm3, 3) OVER (PARTITION BY city_slug ORDER BY hour_slot_utc)` untuk deteksi tren polusi turun `>= 15%`. |
| `updated_at_utc` | `TIMESTAMPTZ` | Timestamp eksekusi `dbt` (`CURRENT_TIMESTAMP`). |

---

#### C. Lapisan `Gold` (Kontrak 1:1 dengan `backend/migrations/001_init_serving.sql`)

Ketiga tabel `Gold` di `DuckDB` wajib memiliki nama kolom, tipe data yang kompatibel langsung, dan batasan nilai (*check constraints*) yang **identik 1:1** dengan `001_init_serving.sql`:

1. **`gold_cities`** *(9 baris; Primary Key: `city_slug`)*
   - Kolom: `city_slug`, `city_name`, `province`, `latitude`, `longitude`, `timezone`, `tz_label`, `active_source`, `active_station_count`, `provider_summary`, `display_order`, `updated_at_utc`.
   - Aturan `active_source` & `provider_summary`:
     - Bila jumlah sensor dengan `is_healthy_sensor = TRUE` di kota tersebut `>= 1`:
       - `active_source = 'sensor_fisik'`
       - `active_station_count = COUNT(healthy_sensors)`
       - `provider_summary = 'Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo'`
     - Bila `0`:
       - `active_source = 'estimasi_model'`
       - `active_station_count = 0`
       - `provider_summary = 'Estimasi Model Area (Open-Meteo)'`

2. **`gold_hourly_scores`** *(Hasil `CROSS JOIN` terfilter `fact_city_hourly_env` x `dim_activities` untuk jendela aktif 48 jam; Primary Key: `city_slug, activity, hour_slot_utc`)*
   - Kolom (20 kolom persis `001_init_serving.sql`):
     `city_slug`, `activity`, `hour_slot_utc`, `hour_local_label`, `local_date`, `is_active_window`, `comfort_score`, `is_safety_capped`, `safety_cap_reason`, `data_source_type`, `apparent_temp_c`, `temp_c`, `us_aqi`, `pm25_ugm3`, `rain_prob_pct`, `precip_mm`, `uv_index`, `wind_kmh`, `hour_reason_text`, `updated_at_utc`.
   - Nilai `safety_cap_reason`: `'rain_prob_gte_70'`, `'us_aqi_gte_155'`, `'wind_kmh_gte_35'`, atau `NULL` saat `is_safety_capped = FALSE`.
   - Rumus 5 sub-skor (`0-100`), bobot per aktivitas, *safety cap*, serta perangkaian deterministik `hour_reason_text` mengimplementasikan spesifikasi pada `docs/product/SCORING_METHODOLOGY.md`.

3. **`gold_daily_decisions`** *(54 baris = `9 kota x 3 aktivitas x 2 horizon_mode`; Primary Key: `city_slug, activity, horizon_mode`)*
   - Kolom (12 kolom persis `001_init_serving.sql`):
     `city_slug`, `activity`, `horizon_mode`, `target_date_local`, `decision_status`, `data_source_type`, `fallback_active`, `badge_text`, `best_windows_json`, `least_risk_window_json`, `avoid_windows_json`, `pipeline_updated_at_utc`.
   - **Aturan Pembentukan Jendela 2 Jam & Penanganan `EC-01` s.d. `EC-04`:**
     - `horizon_mode = 'hari_ini'`: mengevaluasi jam aktif tersisa pada tanggal lokal kota hari ini (`local_date = current_city_local_date` dan `hour_slot_utc >= date_trunc('hour', now_utc)`, dengan jam mulai `05:00` s.d. `19:00` lokal sehingga jendela 2 jam `[start_local, end_local]` selesai paling lambat `21:00` lokal).
     - `horizon_mode = 'besok'`: mengevaluasi seluruh jam aktif pada `local_date = current_city_local_date + 1` (`05:00` s.d. `21:00` lokal).
     - Skor setiap kandidat jendela 2 jam `[T, T+1]` adalah `ROUND((score_T + score_T1) / 2.0)`, dan jendela dinyatakan terkena *safety cap* bila salah satu dari `T` atau `T+1` memiliki `is_safety_capped = TRUE`.
     - Pemilihan Jendela Terbaik #1 dan #2 mewajibkan kedua jendela **tidak tumpang-tindih** (`ABS(hour_diff) >= 2 jam`) dan hanya memilih kandidat yang **tidak terkena *safety cap*** serta memiliki skor rata-rata `>= 50`.
     - Penentuan `decision_status`:
       - `'ideal'`: Jendela #1 ada dan `comfort_score >= 75`.
       - `'compromise'`: Jendela #1 ada dan `comfort_score BETWEEN 50 AND 74`.
       - `'no_ideal_window'` (`EC-01`): Tidak ada satu pun jendela 2 jam tanpa *safety cap* yang mencapai skor `>= 50`. Pada kondisi ini `best_windows_json` **wajib berisi array JSON kosong `[]`**, sementara `least_risk_window_json` diisi 1 objek jendela dengan skor tertinggi di antara sisa jam aktif.
     - Penentuan `badge_text`:
       - Saat `active_source = 'sensor_fisik'` (`fallback_active = FALSE`): `'Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo'`
       - Saat `active_source = 'estimasi_model'` (`fallback_active = TRUE`): `'Estimasi Model Area (Sensor Fisik Lokal Sedang Tidak Aktif)'`
   - **Struktur Kontrak JSONB Wajib (Cocok 1:1 dengan `API_CONTRACT.md` Bagian 2.2):**
     - Setiap elemen `best_windows_json` (dan objek tunggal `least_risk_window_json`, tanpa *field* `rank` atau dengan `rank: 1`):
       ```json
       {
         "rank": 1,
         "start_local": "16:00",
         "end_local": "18:00",
         "hour_slot_utc": "2026-12-16T09:00:00Z",
         "comfort_score": 86,
         "reason_text": "Suhu mulai teduh & polusi sore menurun.",
         "metrics": {
           "apparent_temp_c": 26.4,
           "us_aqi": 58,
           "pm25_ugm3": 15.2,
           "rain_prob_pct": 10,
           "uv_index": 1.8,
           "wind_kmh": 12.0
         }
       }
       ```
     - Setiap elemen `avoid_windows_json` (maksimal 2 rentang jam aktif berurutan/terburuk dengan skor `< 50` atau terkena *safety cap*):
       ```json
       {
         "start_local": "11:00",
         "end_local": "14:00",
         "worst_score": 32,
         "reason_text": "Hindari dulu: suhu siang menyengat & peluang hujan tinggi."
       }
       ```

---

## 5. Spesifikasi SQL 4 Gerbang *Data Quality*, *Hybrid Fallback*, & `dbt test`

Sesuai `NFR-04` dan `EC-02` pada `PRD.md`, klaim `sensor_fisik` hanya sah apabila sensor fisik `OpenAQ` lolos **keempat gerbang uji mutu** secara bersamaan.

### 5.1 Pola SQL Referensi 4 Gerbang Mutu (`dim_sensors.sql`)

```sql
WITH sensor_window AS (
    SELECT
        s.city_slug,
        s.location_id,
        s.sensor_id,
        s.station_name,
        s.provider_name,
        s.station_lat,
        s.station_lon,
        -- Jarak Haversine (km) terhadap titik pusat kota di dim_cities
        2 * 6371.0 * ASIN(SQRT(
            POWER(SIN(RADIANS(s.station_lat - c.latitude) / 2), 2) +
            COS(RADIANS(c.latitude)) * COS(RADIANS(s.station_lat)) *
            POWER(SIN(RADIANS(s.station_lon - c.longitude) / 2), 2)
        )) AS distance_km,
        s.hour_slot_utc,
        s.measured_at_utc,
        s.raw_pm25_ugm3,
        COUNT(s.raw_pm25_ugm3) OVER w6 AS rolling_6h_obs_count,
        STDDEV_SAMP(s.raw_pm25_ugm3) OVER w6 AS rolling_6h_stddev,
        ROW_NUMBER() OVER (
            PARTITION BY s.city_slug, s.sensor_id
            ORDER BY s.measured_at_utc DESC
        ) AS rn_latest
    FROM {{ ref('stg_openaq_sensors') }} AS s
    INNER JOIN {{ ref('dim_cities') }} AS c
        ON s.city_slug = c.city_slug
    WHERE s.hour_slot_utc >= CURRENT_TIMESTAMP - INTERVAL '6 hours'
    WINDOW w6 AS (
        PARTITION BY s.city_slug, s.sensor_id
        ORDER BY s.hour_slot_utc
        RANGE BETWEEN INTERVAL '5 hours' PRECEDING AND CURRENT ROW
    )
)
SELECT
    city_slug,
    location_id,
    sensor_id,
    station_name,
    provider_name,
    ROUND(distance_km, 2) AS distance_km,
    measured_at_utc AS latest_measured_at_utc,
    raw_pm25_ugm3 AS latest_pm25_ugm3,
    rolling_6h_obs_count,
    COALESCE(rolling_6h_stddev, 0.0) AS rolling_6h_stddev,

    -- GERBANG 1: Kesegaran bacaan <= 3 jam dari waktu jalannya pipa
    (measured_at_utc >= CURRENT_TIMESTAMP - INTERVAL '3 hours') AS pass_gate_freshness,

    -- GERBANG 2: Rentang fisik PM2.5 masuk akal (0.5 s.d. 900.0 ug/m3)
    (raw_pm25_ugm3 IS NOT NULL AND raw_pm25_ugm3 BETWEEN 0.5 AND 900.0) AS pass_gate_range,

    -- GERBANG 3: Anti-Frozen Sensor (minimal 2 bacaan dalam 6 jam dengan simpangan baku > 0)
    (rolling_6h_obs_count >= 2 AND COALESCE(rolling_6h_stddev, 0.0) > 0.0) AS pass_gate_unfrozen,

    -- GERBANG 4: Radius stasiun <= 25.0 km dari pusat kota
    (distance_km <= 25.0) AS pass_gate_radius,

    -- KEPUTUSAN GABUNGAN 4 GERBANG
    (
        (measured_at_utc >= CURRENT_TIMESTAMP - INTERVAL '3 hours')
        AND (raw_pm25_ugm3 IS NOT NULL AND raw_pm25_ugm3 BETWEEN 0.5 AND 900.0)
        AND (rolling_6h_obs_count >= 2 AND COALESCE(rolling_6h_stddev, 0.0) > 0.0)
        AND (distance_km <= 25.0)
    ) AS is_healthy_sensor
FROM sensor_window
WHERE rn_latest = 1;
```

### 5.2 Logika Agregasi Multi-Sensor & `COALESCE` *Hybrid Fallback* (`fact_city_hourly_env.sql`)

Apabila sebuah kota (misalnya `jakarta`) memiliki lebih dari satu stasiun dengan `is_healthy_sensor = TRUE`, nilai fisik kota dihitung menggunakan **rata-rata terbobot jarak terbalik (*Inverse-Distance Weighting*)** dengan bobot `1.0 / GREATEST(distance_km, 0.5)` agar stasiun terdekat ke pusat kota memberi kontribusi paling akurat tanpa terdistorsi satu titik ekstrem:

```sql
WITH healthy_city_pm25 AS (
    SELECT
        city_slug,
        COUNT(*) AS healthy_station_count,
        SUM(latest_pm25_ugm3 * (1.0 / GREATEST(distance_km, 0.5)))
            / SUM(1.0 / GREATEST(distance_km, 0.5)) AS weighted_sensor_pm25
    FROM {{ ref('dim_sensors') }}
    WHERE is_healthy_sensor = TRUE
    GROUP BY city_slug
)
SELECT
    w.city_slug,
    w.hour_slot_utc,
    -- Sensor fisik dipakai untuk jam pengamatan berjalan hingga +2 jam ke depan (nowcasting pendek);
    -- prakiraan jam lebih jauh serta kota tanpa sensor sehat otomatis memakai Open-Meteo.
    CASE
        WHEN h.weighted_sensor_pm25 IS NOT NULL
             AND w.hour_slot_utc BETWEEN date_trunc('hour', CURRENT_TIMESTAMP) - INTERVAL '1 hour'
                                     AND date_trunc('hour', CURRENT_TIMESTAMP) + INTERVAL '2 hours'
        THEN ROUND(h.weighted_sensor_pm25, 2)
        ELSE NULL
    END AS sensor_pm25_ugm3,
    ROUND(COALESCE(
        CASE
            WHEN h.weighted_sensor_pm25 IS NOT NULL
                 AND w.hour_slot_utc BETWEEN date_trunc('hour', CURRENT_TIMESTAMP) - INTERVAL '1 hour'
                                         AND date_trunc('hour', CURRENT_TIMESTAMP) + INTERVAL '2 hours'
            THEN h.weighted_sensor_pm25
        END,
        a.model_pm25_ugm3
    ), 2) AS pm25_ugm3,
    CASE
        WHEN h.weighted_sensor_pm25 IS NOT NULL
             AND w.hour_slot_utc BETWEEN date_trunc('hour', CURRENT_TIMESTAMP) - INTERVAL '1 hour'
                                     AND date_trunc('hour', CURRENT_TIMESTAMP) + INTERVAL '2 hours'
        THEN 'sensor_fisik'
        ELSE 'estimasi_model'
    END AS data_source_type
FROM {{ ref('stg_openmeteo_weather') }} AS w
INNER JOIN {{ ref('stg_openmeteo_air') }} AS a
    ON w.city_slug = a.city_slug AND w.hour_slot_utc = a.hour_slot_utc
LEFT JOIN healthy_city_pm25 AS h
    ON w.city_slug = h.city_slug;
```

### 5.3 Matriks Pengujian Otomatis `dbt test` (Gerbang Sebelum Sinkronisasi)

Perintah `uv run dbt build --profiles-dir .` menjalankan pembuatan model dan pengujian secara berurutan. Jika salah satu tes di bawah gagal, tabel hilir dibatalkan dan `sync_to_postgres.py` tidak dijalankan:

| Lapisan & Target | Jenis Tes `dbt` | Aturan Validasi Wajib |
| :--- | :--- | :--- |
| **`dim_cities`** | Schema Test (`not_null`, `unique`, `accepted_values`) | Tepat `9` baris unik `city_slug`; `timezone` hanya di dalam `['Asia/Jakarta', 'Asia/Makassar', 'Asia/Jayapura']`; `tz_label` di dalam `['WIB', 'WITA', 'WIT']`. |
| **`dim_activities`** | Schema + Expression Test | Tepat `3` baris unik (`olahraga_lari`, `komuter_motor`, `santai_keluarga`); `ABS((w_air + w_temp + w_rain + w_uv + w_wind) - 1.0) < 0.0001`. |
| **`fact_city_hourly_env`** | Schema + Range Test | Kombinasi `(city_slug, hour_slot_utc)` unik; `pm25_ugm3 >= 0`; `us_aqi BETWEEN 0 AND 500`; `rain_prob_pct BETWEEN 0 AND 100`; `apparent_temp_c BETWEEN 0.0 AND 60.0`. |
| **`gold_cities`** | Schema Test | Tepat `9` baris; `active_source IN ('sensor_fisik', 'estimasi_model')`; bila `active_source = 'estimasi_model'` maka `active_station_count = 0`. |
| **`gold_hourly_scores`** | Schema + Range Test | `(city_slug, activity, hour_slot_utc)` unik & tidak `NULL`; `comfort_score BETWEEN 0 AND 100`; `LENGTH(hour_local_label) = 5`; `LENGTH(hour_reason_text) BETWEEN 10 AND 180`. |
| **`gold_daily_decisions`** | Schema + Singular SQL Test | Tepat `54` baris (`9 kota x 3 aktivitas x 2 horison`); `decision_status IN ('ideal', 'compromise', 'no_ideal_window')`. |
| **`assert_no_ideal_has_empty_best_windows.sql`** | Singular SQL Test (`EC-01`) | Mengembalikan `0` baris pelanggaran: memastikan setiap baris dengan `decision_status = 'no_ideal_window'` memiliki `json_array_length(best_windows_json) = 0` dan `least_risk_window_json IS NOT NULL`. |
| **`assert_sensor_fisik_passes_all_four_gates.sql`** | Singular SQL Test (`NFR-04`) | Mengembalikan `0` baris pelanggaran: memastikan tidak ada kota berlabel `active_source = 'sensor_fisik'` yang jumlah sensor sehat 4-gerbangnya `= 0`. |
| **`assert_active_window_bounds.sql`** | Singular SQL Test (`FR-02`) | Memastikan seluruh objek jendela di dalam `best_windows_json` berada dalam rentang jam lokal `05:00` hingga `21:00`. |

---

## 6. Sinkronisasi Atomik ke `PostgreSQL`, *Warm Cache*, & Siklus Balik V2

### 6.1 Mekanisme `pipeline/sync_to_postgres.py` (`make sync`)

Setelah `dbt build` sukses di `DuckDB`, skrip `sync_to_postgres.py` membuka koneksi ke `DuckDB` (mode *read-only*) dan satu transaksi tunggal (`BEGIN ... COMMIT`) ke `PostgreSQL` (`DATABASE_URL`) menggunakan `psycopg`:

```mermaid
sequenceDiagram
    participant GHA as "Runner (Makefile / GitHub Actions)"
    participant DDB as "DuckDB (jamsejuk_warehouse.duckdb)"
    participant PG as "PostgreSQL (jamsejuk_serving)"
    participant API as "FastAPI (/api/v1/internal/cache/warm)"

    GHA->>DDB: Baca gold_cities, gold_hourly_scores (48 jam), gold_daily_decisions
    GHA->>PG: BEGIN TRANSACTION
    GHA->>PG: UPSERT gold_cities (9 baris)
    GHA->>PG: UPSERT gold_hourly_scores (jendela -3 jam s.d. +48 jam)
    GHA->>PG: DELETE FROM gold_hourly_scores WHERE hour_slot_utc < NOW() - INTERVAL '24 hours'
    GHA->>PG: UPSERT gold_daily_decisions (54 baris)
    GHA->>PG: COMMIT TRANSACTION
    GHA->>API: POST /api/v1/internal/cache/warm (Header: X-JamSejuk-Token)
    API-->>GHA: 200 OK (TTLCache RAM diperbarui)
```

1. **Jaminan Atomisitas Transaksi:**
   - Ketiga operasi `INSERT ... ON CONFLICT DO UPDATE` dan pemangkasan baris usang dijalankan dalam **1 blok transaksi PostgreSQL**. Jika terjadi kegagalan di tengah jalan, `ROLLBACK` otomatis menjaga data jam sebelumnya tetap utuh tanpa tampilan setengah kosong di aplikasi web.
2. **Penjaga Batas Ukuran `< 50 MB` (`NFR-05`):**
   - `gold_cities`: tetap `9` baris.
   - `gold_daily_decisions`: tetap `54` baris.
   - `gold_hourly_scores`: setiap sinkronisasi hanya mendorong rentang `NOW() - 3 jam` s.d. `NOW() + 48 jam` (`9 kota x 3 aktivitas x 52 jam = ~1.404 baris aktif`), sekaligus menjalankan `DELETE FROM gold_hourly_scores WHERE hour_slot_utc < NOW() - INTERVAL '24 hours'`. Dengan cara ini ukuran tabel `gold_*` di `PostgreSQL` selalu stabil di bawah `5 MB`.
3. **Pemicu Penghangat Cache RAM `FastAPI` (*Cache Warming*):**
   - Tepat setelah `COMMIT` sukses, `sync_to_postgres.py` mengirim permintaan `POST {FASTAPI_INTERNAL_BASE_URL}/api/v1/internal/cache/warm` dengan header `X-JamSejuk-Token: ${JAMSEJUK_CACHE_TOKEN}` dan `timeout = 5.0s`.
   - **Perilaku Toleran Pengembangan Lokal:** Apabila variabel `FASTAPI_INTERNAL_BASE_URL` belum aktif atau server `FastAPI` lokal sedang dimatikan saat pembelajar menjalankan `make sync` sendiri, kegagalan koneksi ke endpoint *cache warm* hanya dicatat sebagai peringatan (`WARNING: FastAPI server unreachable for cache warm, DB sync succeeded`) dan tetap keluar dengan kode sukses (`exit 0`).

### 6.2 Rancangan Penarikan Balik Harian `app_user_feedback` (*Closed-Loop* V2)

Untuk menutup siklus data produk (*first-party telemetry* sesuai `ADR-003` dan `PRD.md` Bagian 7.2):
1. **Jadwal Ekstraksi:** Dijalankan **1 kali sehari** (pukul `00:15 UTC` / `07:15 WIB`) melalui `python -m ingestion.feedback_puller` (atau bendera `--with-feedback` pada `run_ingestion.py`).
2. **Penarikan Inkremental Berbasis *Watermark*:**
   - Skrip membaca nilai maksimum `created_at_utc` terakhir yang sudah tersimpan di `pipeline/data/bronze/user_feedback/_watermark.json` (bawaan awal: `1970-01-01T00:00:00Z`).
   - Menjalankan kueri baca ringan ke `PostgreSQL`:
     ```sql
     SELECT
         feedback_id, city_slug, activity, hour_slot_utc,
         is_comfortable, displayed_score, data_source_type,
         anon_client_id, created_at_utc
     FROM app_user_feedback
     WHERE created_at_utc > %(last_watermark_utc)s
     ORDER BY created_at_utc ASC;
     ```
   - Menyimpan baris baru sebagai berkas `Parquet` ke `pipeline/data/bronze/user_feedback/ingest_date=YYYY-MM-DD/` lalu memperbarui `_watermark.json`.
3. **Pemanfaatan di Gudang Analitik (`stg_user_feedback` -> Model Evaluasi V2):**
   - Menghubungkan (`JOIN`) penilaian nyata pengguna (`is_comfortable`) terhadap kondisi lingkungan aktual pada `(city_slug, activity, hour_slot_utc)` di `fact_city_hourly_env` untuk mengukur *Agreement Rate* (tingkat kecocokan rumus `comfort_score >= 75` terhadap klik `is_comfortable = TRUE`) per kota dan mengkalibrasi bobot suhu terasa vs kelembapan lokal di rilis V2.

---

## 7. Orkestrasi Terjadwal & Panduan Eksekusi Lokal (Windows / Linux CI)

### 7.1 Alur Jadwal Per Jam (`.github/workflows/hourly_pipeline.yml`)
1. `uv sync` di dalam folder `pipeline/`.
2. `uv run python -m ingestion.run_ingestion` (tarik `Open-Meteo` + `OpenAQ v3` ke `Parquet Bronze`).
3. `cd dbt && uv run dbt build --profiles-dir .` (muat `seeds`, bangun `Silver` & `Gold`, jalankan seluruh `dbt test`).
4. `uv run python sync_to_postgres.py` (hanya jalan jika langkah 3 `exit 0`; *upsert* ke `PostgreSQL` + hangatkan cache `FastAPI`).

### 7.2 Kompatibilitas Lingkungan Pengembangan Windows Lokal
Mengikuti catatan perkakas pada `ARCHITECTURE.md` Bagian 6:
- Seluruh skrip Python dijalankan melalui **`uv run`** (menggunakan CPython `3.11`) agar tidak tersandung alias `python` kosong milik Microsoft Store di Windows.
- Path pembacaan berkas `Parquet` di model `Bronze` `dbt` menggunakan format garis miring maju relatif (`read_parquet('../data/bronze/openmeteo_weather/**/*.parquet', hive_partitioning=true)`) yang kompatibel lintas sistem operasi baik di Windows PowerShell lokal maupun runner Linux GitHub Actions.
