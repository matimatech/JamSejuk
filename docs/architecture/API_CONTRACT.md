# Kontrak REST API v1 & Skema Tabel Saji (`API_CONTRACT.md`)

- **Produk:** JamSejuk
- **Versi Kontrak API:** `v1` (`/api/v1`)
- **Status:** Acuan Baku Lintas Tim (*Pipeline -> PostgreSQL -> FastAPI -> Next.js*)

Dokumen ini mengunci nama tabel, tipe kolom `PostgreSQL`, rute HTTP `FastAPI`, serta nama *field* JSON agar pengembangan `pipeline/`, `backend/`, dan `frontend/` berjalan selaras tanpa ketidaksesuaian skema.

---

## 1. Kontrak Skema Database Saji (`PostgreSQL` - `jamsejuk_serving`)

Database saji hanya menyimpan 4 tabel berikut. Tabel `gold_*` diisi ulang secara *idempotent* (`INSERT ... ON CONFLICT DO UPDATE`) oleh `pipeline/sync_to_postgres.py` setiap jam, sedangkan `app_user_feedback` ditulis oleh `FastAPI`.

```sql
-- 1. Daftar Kota Aktif V1 & Status Sensor Terkini
CREATE TABLE IF NOT EXISTS gold_cities (
    city_slug               VARCHAR(32) PRIMARY KEY,
    city_name               VARCHAR(64) NOT NULL,
    province                VARCHAR(64) NOT NULL,
    latitude                DOUBLE PRECISION NOT NULL,
    longitude               DOUBLE PRECISION NOT NULL,
    timezone                VARCHAR(32) NOT NULL,      -- 'Asia/Jakarta' | 'Asia/Makassar' | 'Asia/Jayapura'
    tz_label                VARCHAR(8)  NOT NULL,      -- 'WIB' | 'WITA' | 'WIT'
    active_source           VARCHAR(24) NOT NULL,      -- 'sensor_fisik' | 'estimasi_model'
    active_station_count    INTEGER     NOT NULL DEFAULT 0,
    provider_summary        VARCHAR(128) NOT NULL,
    display_order           INTEGER     NOT NULL DEFAULT 100,
    updated_at_utc          TIMESTAMPTZ NOT NULL
);

-- 2. Skor Kenyamanan Per Jam untuk Pita 48 Jam Aktif
CREATE TABLE IF NOT EXISTS gold_hourly_scores (
    city_slug               VARCHAR(32) NOT NULL REFERENCES gold_cities(city_slug),
    activity                VARCHAR(24) NOT NULL,      -- 'olahraga_lari' | 'komuter_motor' | 'santai_keluarga'
    hour_slot_utc           TIMESTAMPTZ NOT NULL,
    hour_local_label        CHAR(5)     NOT NULL,      -- Format 'HH:MM' sesuai timezone kota, mis. '16:00'
    local_date              DATE        NOT NULL,      -- Tanggal lokal kota tujuan
    is_active_window        BOOLEAN     NOT NULL,      -- TRUE untuk rentang jam aktif 05:00 - 21:00 lokal
    comfort_score           SMALLINT    NOT NULL CHECK (comfort_score BETWEEN 0 AND 100),
    is_safety_capped        BOOLEAN     NOT NULL DEFAULT FALSE,
    safety_cap_reason       VARCHAR(64),
    data_source_type        VARCHAR(24) NOT NULL,      -- 'sensor_fisik' | 'estimasi_model'
    apparent_temp_c         NUMERIC(4,1) NOT NULL,
    temp_c                  NUMERIC(4,1) NOT NULL,
    us_aqi                  SMALLINT    NOT NULL,
    pm25_ugm3               NUMERIC(6,2) NOT NULL,
    rain_prob_pct           SMALLINT    NOT NULL CHECK (rain_prob_pct BETWEEN 0 AND 100),
    precip_mm               NUMERIC(5,2) NOT NULL DEFAULT 0,
    uv_index                NUMERIC(4,1) NOT NULL,
    wind_kmh                NUMERIC(5,1) NOT NULL,
    hour_reason_text        VARCHAR(180) NOT NULL,
    updated_at_utc          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (city_slug, activity, hour_slot_utc)
);

CREATE INDEX IF NOT EXISTS idx_gold_hourly_lookup
    ON gold_hourly_scores (city_slug, activity, local_date, hour_slot_utc);

-- 3. Ringkasan Keputusan Jendela Jam Terbaik per Kota, Aktivitas, & Horison Hari
CREATE TABLE IF NOT EXISTS gold_daily_decisions (
    city_slug               VARCHAR(32) NOT NULL REFERENCES gold_cities(city_slug),
    activity                VARCHAR(24) NOT NULL,
    horizon_mode            VARCHAR(16) NOT NULL,      -- 'hari_ini' | 'besok'
    target_date_local       DATE        NOT NULL,
    decision_status         VARCHAR(24) NOT NULL,      -- 'ideal' | 'compromise' | 'no_ideal_window'
    data_source_type        VARCHAR(24) NOT NULL,      -- 'sensor_fisik' | 'estimasi_model'
    fallback_active         BOOLEAN     NOT NULL DEFAULT FALSE,
    badge_text              VARCHAR(140) NOT NULL,
    best_windows_json       JSONB       NOT NULL,      -- Array 0..2 objek BestWindowItem
    least_risk_window_json  JSONB,                     -- Objek WindowItem saat decision_status = 'no_ideal_window'
    avoid_windows_json      JSONB       NOT NULL,      -- Array 0..2 objek AvoidWindowItem
    pipeline_updated_at_utc TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (city_slug, activity, horizon_mode)
);

-- 4. Rekaman Umpan Balik Kenyamanan Pengguna 1-Klik (Tanpa Login)
CREATE TABLE IF NOT EXISTS app_user_feedback (
    feedback_id             VARCHAR(36) PRIMARY KEY,
    city_slug               VARCHAR(32) NOT NULL,
    activity                VARCHAR(24) NOT NULL,
    hour_slot_utc           TIMESTAMPTZ NOT NULL,
    is_comfortable          BOOLEAN     NOT NULL,
    displayed_score         SMALLINT    NOT NULL CHECK (displayed_score BETWEEN 0 AND 100),
    data_source_type        VARCHAR(24) NOT NULL,
    anon_client_id          VARCHAR(64) NOT NULL,
    created_at_utc          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_feedback_once_per_slot
        UNIQUE (anon_client_id, city_slug, activity, hour_slot_utc)
);

CREATE INDEX IF NOT EXISTS idx_feedback_created_at
    ON app_user_feedback (created_at_utc);
```

---

## 2. Spesifikasi Endpoint REST API (`FastAPI` `/api/v1`)

### 2.1 `GET /api/v1/cities`
Mengembalikan daftar kota aktif V1 terurut berdasarkan `display_order`.
- **Header Cache:** `Cache-Control: public, s-maxage=1800, stale-while-revalidate=3600`

*(Contoh Payload Respons `200 OK`)*:
```json
{
  "updated_at_utc": "2026-12-16T08:04:00Z",
  "default_city_slug": "jakarta",
  "cities": [
    {
      "slug": "jakarta",
      "name": "Jakarta",
      "province": "DKI Jakarta",
      "timezone": "Asia/Jakarta",
      "tz_label": "WIB",
      "active_source": "sensor_fisik",
      "active_station_count": 4
    },
    {
      "slug": "denpasar",
      "name": "Denpasar",
      "province": "Bali",
      "timezone": "Asia/Makassar",
      "tz_label": "WITA",
      "active_source": "estimasi_model",
      "active_station_count": 0
    }
  ]
}
```

### 2.2 `GET /api/v1/cities/{city_slug}/recommendations`
Mengembalikan kartu keputusan utama untuk kombinasi kota dan mode aktivitas.
- **Query Parameter:** `activity` (opsional, bawaan: `olahraga_lari`; nilai sah: `olahraga_lari` | `komuter_motor` | `santai_keluarga`).
- **Aturan Dinamis Waktu & Kesegaran di Backend:**
  1. Hitung jam lokal kota saat ini dari `city.timezone`. Jika jam lokal kota `>= 21:00`, pilih baris `horizon_mode = 'besok'`; selain itu pilih `'hari_ini'`.
  2. Hitung `age_minutes` dari selisih waktu sekarang terhadap `pipeline_updated_at_utc`:
     - `< 120` menit -> `freshness.status = "fresh"`
     - `120` sampai `360` menit -> `freshness.status = "stale_warning"`
     - `> 360` menit -> `freshness.status = "stale_critical"`
- **Header Cache:** `Cache-Control: public, s-maxage=900, stale-while-revalidate=2700`
- **Respons Gagal:** `404 Not Found` jika `city_slug` tidak terdaftar; `422 Unprocessable Entity` jika `activity` tidak sah.

*(Contoh Payload Respons `200 OK` - Kondisi Normal `ideal`)*:
```json
{
  "city": {
    "slug": "bandung",
    "name": "Bandung",
    "province": "Jawa Barat",
    "timezone": "Asia/Jakarta",
    "tz_label": "WIB"
  },
  "activity": "olahraga_lari",
  "horizon": {
    "mode": "hari_ini",
    "label": "Hari Ini",
    "target_date_local": "2026-12-16"
  },
  "freshness": {
    "updated_at_utc": "2026-12-16T08:04:00Z",
    "updated_at_local": "2026-12-16T15:04:00+07:00",
    "updated_time_short": "15:04 WIB",
    "age_minutes": 18,
    "status": "fresh"
  },
  "data_source": {
    "type": "sensor_fisik",
    "fallback_active": false,
    "badge_text": "Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo"
  },
  "decision_status": "ideal",
  "best_windows": [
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
    },
    {
      "rank": 2,
      "start_local": "06:00",
      "end_local": "08:00",
      "hour_slot_utc": "2026-12-16T23:00:00Z",
      "comfort_score": 81,
      "reason_text": "Udara pagi bersih & sinar UV masih ramah.",
      "metrics": {
        "apparent_temp_c": 24.8,
        "us_aqi": 64,
        "pm25_ugm3": 18.0,
        "rain_prob_pct": 15,
        "uv_index": 1.2,
        "wind_kmh": 8.5
      }
    }
  ],
  "least_risk_window": null,
  "avoid_windows": [
    {
      "start_local": "11:00",
      "end_local": "14:00",
      "worst_score": 32,
      "reason_text": "Hindari dulu: suhu siang menyengat & peluang hujan tinggi."
    }
  ],
  "hourly_strip": [
    {
      "hour_local": "16:00",
      "hour_slot_utc": "2026-12-16T09:00:00Z",
      "comfort_score": 88,
      "is_safety_capped": false,
      "apparent_temp_c": 26.6,
      "us_aqi": 56,
      "rain_prob_pct": 10
    },
    {
      "hour_local": "17:00",
      "hour_slot_utc": "2026-12-16T10:00:00Z",
      "comfort_score": 84,
      "is_safety_capped": false,
      "apparent_temp_c": 26.2,
      "us_aqi": 60,
      "rain_prob_pct": 10
    }
  ]
}
```

### 2.3 `GET /api/v1/cities/{city_slug}/share-meta`
Menyediakan metadata SEO halaman kota (`/kota/{city_slug}`), data untuk perender gambar kartu `next/og`, dan teks siap kirim ke WhatsApp.
- **Query Parameter:** `activity` (bawaan: `olahraga_lari`).
- **Header Cache:** `Cache-Control: public, s-maxage=900, stale-while-revalidate=2700`

*(Contoh Payload Respons `200 OK`)*:
```json
{
  "city_slug": "bandung",
  "city_name": "Bandung",
  "tz_label": "WIB",
  "activity": "olahraga_lari",
  "activity_label": "Olahraga / Lari",
  "decision_status": "ideal",
  "slot_version": "2026121615",
  "seo": {
    "title": "JamSejuk Bandung Hari Ini: Jam Terbaik Olahraga 16.00-18.00 WIB",
    "description": "Skor kenyamanan 86/100 (Suhu mulai teduh & polusi sore menurun). Hindari pukul 11.00-14.00 WIB. Cek jadwal nyaman keluar rumah tanpa login.",
    "canonical_path": "/kota/bandung"
  },
  "share_card": {
    "og_image_path": "/api/og?city=bandung&activity=olahraga_lari&slot=2026121615",
    "headline_window": "16:00 - 18:00 WIB",
    "headline_score": 86,
    "headline_reason": "Suhu mulai teduh & polusi sore menurun.",
    "avoid_summary": "11:00 - 14:00 WIB",
    "source_badge": "Sensor Fisik Darat",
    "whatsapp_text": "JamSejuk Bandung Hari Ini (Mode: Olahraga/Lari)\n- Jam paling nyaman: 16.00 - 18.00 WIB (Skor 86/100)\n- Alasan: Suhu mulai teduh & polusi sore menurun.\n- Sebaiknya hindari: 11.00 - 14.00 WIB\nCek jadwal kotamu (tanpa login): https://jamsejuk.id/kota/bandung"
  }
}
```

### 2.4 `POST /api/v1/feedback`
Merekam umpan balik 1-klik pengguna tanpa login secara *idempotent*.
- **Pembatas Laju (*Rate Limit*):** Maksimal `10 permintaan / menit` per alamat IP (`429 Too Many Requests` bila terlampaui).
- **Perilaku Duplikat:** Jika kombinasi `(anon_client_id, city_slug, activity, hour_slot_utc)` sudah pernah dikirim, server tetap membalas `200 OK` dengan `"recorded": false, "duplicate_ignored": true` (bukan error `500`/`409` yang mengganggu layar pengguna).

*(Contoh Request Body)*:
```json
{
  "city_slug": "bandung",
  "activity": "olahraga_lari",
  "hour_slot_utc": "2026-12-16T09:00:00Z",
  "is_comfortable": true,
  "displayed_score": 86,
  "data_source_type": "sensor_fisik",
  "anon_client_id": "b7e2c1a0-94f1-4c3d-8a21-55f901e2d3c4"
}
```

*(Contoh Response `201 Created`)*:
```json
{
  "recorded": true,
  "duplicate_ignored": false,
  "feedback_id": "fb_01JFA9K2M8X7P4Q",
  "message": "Terima kasih, penilaian kenyamananmu sudah tercatat."
}
```

### 2.5 `GET /api/v1/health` & `POST /api/v1/internal/cache/warm`
- **`GET /api/v1/health`:** Mengembalikan status server, keterhubungan database, jumlah entri cache RAM aktif, dan usia data pipa terakhir (`pipeline_age_minutes`).
- **`POST /api/v1/internal/cache/warm`:** Memerlukan header `X-JamSejuk-Token` yang cocok dengan `JAMSEJUK_CACHE_TOKEN`; membersihkan `TTLCache` lama dan memuat ulang data segar untuk 9 kota x 3 aktivitas ke RAM.

### 2.6 Format Standar Pesan Galat (*Error Envelope*)
Seluruh respons gagal (`400`, `401`, `404`, `422`, `429`, `503`) menggunakan struktur seragam:
```json
{
  "error": {
    "code": "CITY_NOT_FOUND",
    "message": "Kota 'atlantis' belum tersedia di cakupan JamSejuk V1."
  }
}
```
