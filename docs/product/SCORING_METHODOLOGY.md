# Spesifikasi Resmi Metodologi Penilaian JamSejuk (`SCORING_METHODOLOGY.md`)

- **Nama Produk:** JamSejuk (*"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*)
- **Versi Dokumen:** `1.0.0` (Fase 1 - *Docs-First Gate*)
- **Status Dokumen:** Terkunci untuk Eksekusi Fase 2 (`jamsejuk_dbt` & `pytest`)
- **Pemilik Dokumen:** Project Ideation Partner
- **Dokumen Acuan Terkait:** `docs/product/PRD.md`, `docs/architecture/ARCHITECTURE.md`, `docs/architecture/API_CONTRACT.md`, `backend/migrations/001_init_serving.sql`, `docs/product/golden_test_vectors.json`

---

## 1. Tujuan & Prinsip Desain Metodologi Penilaian

Dokumen ini menjadi sumber kebenaran matematis tunggal (*single mathematical source of truth*) untuk mengubah data cuaca dan kualitas udara per jam menjadi:
1. **Skor Kenyamanan Per Jam (`comfort_score`, skala bulat `0 - 100`)** pada tabel `gold_hourly_scores`.
2. **Keputusan Jendela Waktu Harian (`best_windows`, `least_risk_window`, `avoid_windows`, `decision_status`)** pada tabel `gold_daily_decisions`.
3. **Kalimat Alasan Otomatis 1 Kalimat (`hour_reason_text` & `reason_text`)** yang 100% deterministik berbasis aturan SQL tanpa pemanggilan LLM.

Tiga prinsip utama yang dijaga dalam rumus ini:
- **Reprodusibilitas 100% Lintas Bahasa (DuckDB SQL, PostgreSQL, Python):** Seluruh aturan pembulatan menggunakan `FLOOR(x + 0.5)` untuk nilai non-negatif agar tidak terjadi selisih 1 poin akibat *banker's rounding* (`round-half-to-even`) antara `dbt-duckdb` dan `pytest`.
- **Perlindungan Keselamatan Nyata (*Safety Cap*):** Rata-rata tertimbang tidak boleh menyembunyikan bahaya tunggal (hujan lebat, polusi pekat, atau angin jalanan ekstrem).
- **Kejujuran Zona Waktu Lokal Kota Tujuan:** Seluruh evaluasi jam aktif dan pergeseran malam mengacu pada zona waktu IANA kota tujuan (`Asia/Jakarta`, `Asia/Makassar`, `Asia/Jayapura`), bukan zona waktu server UTC maupun browser pengunjung.

---

## 2. Rentang Jam Aktif Evaluasi (`05:00 - 21:00` Lokal) & Pergeseran Horison

### 2.1 Definisi Jam Lokal & Slot Jam Aktif (`is_active_window`)
Setiap baris `hour_slot_utc` (`TIMESTAMPTZ`) merepresentasikan interval 1 jam ke depan `[HH:00, HH+1:00)` dalam waktu lokal kota tujuan:

```sql
-- Konversi slot UTC ke waktu lokal kota tujuan di DuckDB / PostgreSQL
timezone(c.timezone, f.hour_slot_utc)                           AS local_ts,
CAST(timezone(c.timezone, f.hour_slot_utc) AS DATE)             AS local_date,
EXTRACT(HOUR FROM timezone(c.timezone, f.hour_slot_utc))::INT   AS local_hour,
STRFTIME(timezone(c.timezone, f.hour_slot_utc), '%H:%M')        AS hour_local_label,
(EXTRACT(HOUR FROM timezone(c.timezone, f.hour_slot_utc)) BETWEEN 5 AND 20) AS is_active_window
```

Ketentuan batas slot jam aktif:
- **Slot 1 Jam Aktif (`is_active_window = TRUE`):** `local_hour` bernilai **`5` s.d. `20`** (`16` slot per hari, dimulai dari slot `05:00` yang mencakup `05:00 - 06:00` hingga slot `20:00` yang menutup rentang pukul `20:00 - 21:00` waktu lokal kota).
- **Slot Malam Non-Aktif (`is_active_window = FALSE`):** `local_hour` bernilai `21, 22, 23, 0, 1, 2, 3, 4`. Slot malam **tetap wajib dihitung dan disimpan** dalam pita 48 jam `Silver`/`gold_hourly_scores` agar fungsi jendela `LAG(..., 3)` pada pukul `05:00`, `06:00`, dan `07:00` pagi dapat membaca data 3 jam sebelumnya (`02:00`, `03:00`, `04:00`) tanpa menghasilkan `NULL`, tetapi **dilarang** dipilih sebagai kandidat `best_windows`, `least_risk_window`, maupun `avoid_windows`.
- **Kandidat Jendela 2 Jam Berurutan:** Pasangan dua slot aktif berurutan `(h, h + 1)` pada `local_date` yang sama, dengan `h` dari **`5` (`05:00 - 07:00`)** hingga **`19` (`19:00 - 21:00`)** (`15` kandidat jendela 2 jam per hari penuh).

### 2.2 Aturan Pergeseran Horison Otomatis (`hari_ini` vs `besok`)

```mermaid
flowchart LR
    A["Waktu Lokal Kota Tujuan Saat Ini (h_now)"] --> B{"Apakah h_now >= 21?"}
    B -->|"Tidak (00:00 - 20:59 Lokal)"| C["horizon.mode = 'hari_ini'\nlabel = 'Hari Ini'\ntarget_date_local = D_lokal"]
    B -->|"Ya (21:00 - 23:59 Lokal)"| D["horizon.mode = 'besok'\nlabel = 'Rekomendasi Besok'\ntarget_date_local = D_lokal + 1 Hari"]
```

Pemisahan tugas antara pipa `dbt` dan `FastAPI` mengikuti `API_CONTRACT.md` Bagian 1 & 2.2:
1. **Pra-Komputasi Dua Horison di `gold_daily_decisions` (`pipeline/`):**
   Setiap siklus jam, pipa `dbt` membangun **dua baris** untuk setiap `(city_slug, activity)`:
   - **`horizon_mode = 'hari_ini'` (`target_date_local = D_lokal`):** Mengevaluasi kandidat jendela 2 jam pada tanggal lokal hari ini yang belum terlewat, yaitu `start_hour >= GREATEST(5, LEAST(h_pipeline_lokal, 19))` dan `start_hour <= 19`. *(Catatan transisi pukul `20:00 - 20:59` lokal ketika `h_pipeline_lokal = 20`: `LEAST(20, 19)` mempertahankan jendela penutup `19:00 - 21:00` hingga tepat pukul `21:00` lokal; pada pengujian batch tanggal statis/historis, evaluasi dilakukan penuh untuk `start_hour BETWEEN 5 AND 19`).*
   - **`horizon_mode = 'besok'` (`target_date_local = D_lokal + 1`):** Mengevaluasi seluruh `15` kandidat jendela 2 jam (`05:00 - 07:00` s.d. `19:00 - 21:00`) pada tanggal lokal esok hari.
2. **Pemilihan Horison Dinamis di `FastAPI` (`backend/`):**
   Saat melayani `GET /api/v1/cities/{city_slug}/recommendations` atau `/share-meta`, server memeriksa jam lokal kota tujuan saat permintaan masuk (`EXTRACT(HOUR FROM NOW() AT TIME ZONE city.timezone)`):
   - Jika **`jam_lokal < 21`** -> sajikan baris `horizon_mode = 'hari_ini'` (`horizon.label = "Hari Ini"`).
   - Jika **`jam_lokal >= 21`** -> sajikan baris `horizon_mode = 'besok'` (`horizon.label = "Rekomendasi Besok"`).

---

## 3. Konversi Baku `PM2.5 -> US AQI` & Normalisasi 5 Sub-Skor (`0 - 100`)

### 3.1 Aturan Standar Pembulatan Bebas Selisih (*Cross-Runtime Rounding*)
Untuk mencegah perbedaan hasil antara `DuckDB`, `PostgreSQL`, dan `Python`:
- **Pembulatan 2 Desimal (`ROUND_2`):** Untuk nilai non-negatif $x \ge 0$:
  $$\text{ROUND\_2}(x) = \frac{\lfloor 100x + 0.5 \rfloor}{100.0}$$
- **Pembulatan Bilangan Bulat (`ROUND_INT`):** Untuk nilai non-negatif $x \ge 0$:
  $$\text{ROUND\_INT}(x) = \lfloor x + 0.5 \rfloor$$

### 3.2 Konversi `pm25_ugm3` ke `us_aqi` (Saat `data_source_type = 'sensor_fisik'`)
`OpenAQ API v3` mengirimkan konsentrasi partikel halus `pm25_ugm3` ($\mu\text{g/m}^3$) tanpa nilai `us_aqi`, sedangkan `Open-Meteo` menyediakan keduanya. Agar `us_aqi` selalu seragam dan selaras dengan angka pada `API_CONTRACT.md`, konversi `pm25_ugm3` ke `us_aqi` memakai kurva kontinu *US EPA Breakpoints* berikut (digunakan wajib saat `us_aqi` hulu bernilai `NULL` atau saat sumber berasal dari `sensor_fisik`):

| Rentang `pm25_ugm3` ($p$, $\mu\text{g/m}^3$) | Rentang `us_aqi` | Rumus Interpolasi Linear Sebelum `ROUND_INT` |
| :--- | :---: | :--- |
| $0.0 \le p \le 12.0$ | `0 - 50` | $\frac{50.0}{12.0} \times p$ |
| $12.0 < p \le 35.4$ | `50 - 100` | $50.0 + \frac{p - 12.0}{23.4} \times 50.0$ |
| $35.4 < p \le 55.4$ | `100 - 150` | $100.0 + \frac{p - 35.4}{20.0} \times 50.0$ |
| $55.4 < p \le 150.4$ | `150 - 200` | $150.0 + \frac{p - 55.4}{95.0} \times 50.0$ |
| $150.4 < p \le 250.4$ | `200 - 300` | $200.0 + \frac{p - 150.4}{100.0} \times 100.0$ |
| $p > 250.4$ | `300 - 500` | $\min\left(500.0,\; 300.0 + \frac{p - 250.4}{250.0} \times 200.0\right)$ |

Ekspresi SQL siap pakai:
```sql
CAST(FLOOR(
    CASE
        WHEN pm25_ugm3 <= 0.0   THEN 0.0
        WHEN pm25_ugm3 <= 12.0  THEN (50.0 / 12.0) * pm25_ugm3
        WHEN pm25_ugm3 <= 35.4  THEN 50.0 + ((pm25_ugm3 - 12.0) / 23.4) * 50.0
        WHEN pm25_ugm3 <= 55.4  THEN 100.0 + ((pm25_ugm3 - 35.4) / 20.0) * 50.0
        WHEN pm25_ugm3 <= 150.4 THEN 150.0 + ((pm25_ugm3 - 55.4) / 95.0) * 50.0
        WHEN pm25_ugm3 <= 250.4 THEN 200.0 + ((pm25_ugm3 - 150.4) / 100.0) * 100.0
        ELSE LEAST(500.0, 300.0 + ((pm25_ugm3 - 250.4) / 250.0) * 200.0)
    END + 0.5
) AS SMALLINT) AS us_aqi
```

### 3.3 Rumus Matematis & Ekspresi SQL 5 Sub-Skor (`0.00` s.d. `100.00`)
Setiap sub-skor dinormalisasi ke rentang kontinu `[0.00, 100.00]` (makin tinggi makin nyaman bagi manusia di kota tropis Indonesia) lalu dibulatkan ke **2 angka desimal** menggunakan `FLOOR(val * 100.0 + 0.5) / 100.0`:

#### 1. Sub-Skor Suhu Terasa (`s_temp`, input: `apparent_temp_c` dalam `°C`)
$$
S_{\text{temp}}(T) =
\begin{cases}
100.0, & 22.0 \le T \le 27.0 \\
100.0 \times \dfrac{38.0 - T}{11.0}, & 27.0 < T < 38.0 \\
0.0, & T \ge 38.0 \\
100.0 - 5.0 \times (22.0 - T), & 14.0 \le T < 22.0 \\
\max\bigl(0.0,\; 60.0 - 7.5 \times (14.0 - T)\bigr), & T < 14.0
\end{cases}
$$

```sql
FLOOR((
    CASE
        WHEN apparent_temp_c BETWEEN 22.0 AND 27.0 THEN 100.0
        WHEN apparent_temp_c > 27.0 AND apparent_temp_c < 38.0
            THEN 100.0 * (38.0 - apparent_temp_c) / 11.0
        WHEN apparent_temp_c >= 38.0 THEN 0.0
        WHEN apparent_temp_c >= 14.0 AND apparent_temp_c < 22.0
            THEN 100.0 - 5.0 * (22.0 - apparent_temp_c)
        ELSE GREATEST(0.0, 60.0 - 7.5 * (14.0 - apparent_temp_c))
    END
) * 100.0 + 0.5) / 100.0 AS s_temp
```

#### 2. Sub-Skor Kualitas Udara (`s_air`, input: `us_aqi` bulat)
$$
S_{\text{air}}(A) =
\begin{cases}
100.0, & A \le 50 \\
100.0 - 0.8 \times (A - 50), & 50 < A \le 100 \\
60.0 - 0.7 \times (A - 100), & 100 < A \le 150 \\
25.0 - 0.5 \times (A - 150), & 150 < A < 200 \\
0.0, & A \ge 200
\end{cases}
$$

```sql
FLOOR((
    CASE
        WHEN us_aqi <= 50  THEN 100.0
        WHEN us_aqi <= 100 THEN 100.0 - 0.8 * (us_aqi - 50.0)
        WHEN us_aqi <= 150 THEN 60.0 - 0.7 * (us_aqi - 100.0)
        WHEN us_aqi <  200 THEN 25.0 - 0.5 * (us_aqi - 150.0)
        ELSE 0.0
    END
) * 100.0 + 0.5) / 100.0 AS s_air
```

#### 3. Sub-Skor Peluang & Curah Hujan (`s_rain`, input: `rain_prob_pct` `%` dan `precip_mm` `mm/jam`)
Jika prakiraan curah hujan melampaui `2.0 mm/jam`, sub-skor hujan langsung terkunci `0.0` walaupun persentase peluang hujan di bawah `85%`:
$$
S_{\text{rain}}(P, R) =
\begin{cases}
0.0, & R > 2.0 \;\text{atau}\; P \ge 85 \\
100.0, & R \le 2.0 \;\text{dan}\; P \le 15 \\
100.0 \times \dfrac{85.0 - P}{70.0}, & R \le 2.0 \;\text{dan}\; 15 < P < 85
\end{cases}
$$

```sql
FLOOR((
    CASE
        WHEN precip_mm > 2.0 OR rain_prob_pct >= 85 THEN 0.0
        WHEN rain_prob_pct <= 15 THEN 100.0
        ELSE 100.0 * (85.0 - rain_prob_pct) / 70.0
    END
) * 100.0 + 0.5) / 100.0 AS s_rain
```

#### 4. Sub-Skor Indeks Sinar UV (`s_uv`, input: `uv_index`)
Kurva linear kontinu melewati titik jangkar `(<=2.0 -> 100, 5.0 -> 80, 7.0 -> 50, 8.0 -> 25, >=11.0 -> 0)`:
$$
S_{\text{uv}}(U) =
\begin{cases}
100.0, & U \le 2.0 \\
100.0 - \dfrac{20.0}{3.0}(U - 2.0), & 2.0 < U \le 5.0 \\
80.0 - 15.0(U - 5.0), & 5.0 < U \le 7.0 \\
50.0 - 25.0(U - 7.0), & 7.0 < U \le 8.0 \\
25.0 \times \dfrac{11.0 - U}{3.0}, & 8.0 < U < 11.0 \\
0.0, & U \ge 11.0
\end{cases}
$$

```sql
FLOOR((
    CASE
        WHEN uv_index <= 2.0 THEN 100.0
        WHEN uv_index <= 5.0 THEN 100.0 - (20.0 / 3.0) * (uv_index - 2.0)
        WHEN uv_index <= 7.0 THEN 80.0 - 15.0 * (uv_index - 5.0)
        WHEN uv_index <= 8.0 THEN 50.0 - 25.0 * (uv_index - 7.0)
        WHEN uv_index < 11.0 THEN 25.0 * (11.0 - uv_index) / 3.0
        ELSE 0.0
    END
) * 100.0 + 0.5) / 100.0 AS s_uv
```

#### 5. Sub-Skor Kecepatan Angin (`s_wind`, input: `wind_kmh` `km/jam`)
Udara terlalu diam (`0 km/jam`) di iklim tropis lembap terasa sedikit pengap (`85.0`), naik ke puncak sepoi penyegar `100.0` pada `5.0 - 18.0 km/jam`, lalu turun menuju `0.0` pada `40.0 km/jam`:
$$
S_{\text{wind}}(W) =
\begin{cases}
\max(0.0,\; 85.0 + 3.0 W), & W < 5.0 \\
100.0, & 5.0 \le W \le 18.0 \\
100.0 \times \dfrac{40.0 - W}{22.0}, & 18.0 < W < 40.0 \\
0.0, & W \ge 40.0
\end{cases}
$$

```sql
FLOOR((
    CASE
        WHEN wind_kmh < 5.0   THEN GREATEST(0.0, 85.0 + 3.0 * wind_kmh)
        WHEN wind_kmh <= 18.0 THEN 100.0
        WHEN wind_kmh < 40.0  THEN 100.0 * (40.0 - wind_kmh) / 22.0
        ELSE 0.0
    END
) * 100.0 + 0.5) / 100.0 AS s_wind
```

---

## 4. Matriks Bobot 3 Mode Aktivitas Baku & Aturan *Safety Cap*

### 4.1 Tabel Bobot Resmi (`dim_activities`)
Jumlah bobot kelima faktor pada setiap mode aktivitas wajib tepat `1.00` (`100%`):

| Kode Aktivitas Baku (`activity`) | Label Tampil UI | `w_air` (Udara) | `w_temp` (Suhu) | `w_rain` (Hujan) | `w_uv` (UV) | `w_wind` (Angin) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `olahraga_lari` | **Olahraga / Lari** | `0.35` | `0.30` | `0.20` | `0.10` | `0.05` |
| `komuter_motor` | **Komuter Motor** | `0.15` | `0.15` | `0.45` | `0.05` | `0.20` |
| `santai_keluarga` | **Santai / Keluarga** | `0.30` | `0.25` | `0.25` | `0.15` | `0.05` |

Perhitungan **Skor Dasar Tertimbang (`base_score`, 2 desimal)**:
```sql
FLOOR((
    w_air * s_air + w_temp * s_temp + w_rain * s_rain + w_uv * s_uv + w_wind * s_wind
) * 100.0 + 0.5) / 100.0 AS base_score
```

### 4.2 Aturan Pengaman Kondisi Ekstrem (*Safety Cap*)
Tiga pemicu *Safety Cap* dievaluasi secara independen per baris `(city_slug, activity, hour_slot_utc)`:

| Nama Pemicu | Berlaku pada `activity` | Syarat Pemicu Baku | Batas Maksimal Skor (`cap`) |
| :--- | :--- | :--- | :---: |
| **`aqi_cap`** | `olahraga_lari`, `santai_keluarga` | `us_aqi >= 155` | **`30`** |
| **`rain_cap`** | Semua 3 mode aktivitas | `rain_prob_pct >= 70 OR precip_mm > 2.0` | **`35`** |
| **`wind_cap`** | Khusus `komuter_motor` | `wind_kmh >= 35.0` | **`35`** |

Ketentuan kolom `is_safety_capped`, `safety_cap_reason`, dan `comfort_score` pada `gold_hourly_scores`:
1. **`is_safety_capped`:** Bernilai `TRUE` apabila **minimal satu** dari ketiga pemicu di atas terpenuhi pada mode aktivitas tersebut (meskipun `base_score` kebetulan sudah lebih rendah dari angka `cap`), sehingga jam tersebut tetap ditandai tidak layak direkomendasikan.
2. **`effective_cap`:** Nilai minimum dari seluruh `cap` yang aktif (misal `30.0` jika `aqi_cap` dan `rain_cap` aktif bersamaan; `100.0` jika tidak ada *cap* aktif).
3. **`safety_cap_reason` (kode kanonis `VARCHAR(64)` atau `NULL`):**
   - `'aqi_and_rain'` jika `aqi_cap AND rain_cap`
   - `'aqi_unhealthy'` jika hanya `aqi_cap`
   - `'rain_and_wind'` jika `rain_cap AND wind_cap`
   - `'rain_high'` jika hanya `rain_cap`
   - `'wind_strong'` jika hanya `wind_cap`
   - `NULL` jika `is_safety_capped = FALSE`
4. **`comfort_score` (`SMALLINT`, `0 - 100`):**
   ```sql
   CAST(FLOOR(LEAST(base_score, effective_cap) + 0.5) AS SMALLINT) AS comfort_score
   ```

---

## 5. Agregasi Jendela 2 Jam, `decision_status`, `avoid_windows`, & `least_risk_window`

### 5.1 Pembentukan Kandidat Jendela 2 Jam Berurutan ($W_h$)
Untuk setiap `(city_slug, activity, local_date)`, gabungkan dua slot aktif berurutan $h$ dan $h+1$ ($5 \le h \le 19$, selisih waktu tepat `1 jam` / `3600 detik`):
- `start_local`: `hour_local_label` milik slot $h$ (contoh: `"16:00"`).
- `end_local`: label jam penutup `LPAD((h + 2)::TEXT, 2, '0') || ':00'` (contoh: `"18:00"`).
- `hour_slot_utc`: `hour_slot_utc` milik slot pembuka $h$.
- `window_score` (`comfort_score` jendela): `CAST(FLOOR((score_h + score_{h+1}) / 2.0 + 0.5) AS SMALLINT)`.
- `window_is_capped`: `(is_safety_capped_h OR is_safety_capped_{h+1})`.
- Objek ringkasan `metrics` pada jendela (selaras dengan contoh `API_CONTRACT.md` Bagian 2.2):
  - `apparent_temp_c`: `ROUND_1((apparent_temp_h + apparent_temp_{h+1}) / 2.0)` (`FLOOR(x * 10 + 0.5) / 10.0`)
  - `us_aqi`: `ROUND_INT((us_aqi_h + us_aqi_{h+1}) / 2.0)`
  - `pm25_ugm3`: `ROUND_2((pm25_h + pm25_{h+1}) / 2.0)`
  - `rain_prob_pct`: `GREATEST(rain_prob_h, rain_prob_{h+1})` *(mengambil peluang hujan puncak di antara kedua jam agar risiko hujan di jam kedua tidak tersamar)*
  - `uv_index`: `ROUND_1((uv_h + uv_{h+1}) / 2.0)`
  - `wind_kmh`: `ROUND_1((wind_h + wind_{h+1}) / 2.0)`
- `reason_text` jendela: Diambil dari `hour_reason_text` milik slot penyusun ($h$ atau $h+1$) yang memiliki `comfort_score` lebih tinggi (jika seri, pilih slot pembuka $h$).

### 5.2 Pemilihan `best_windows` (Maksimal 2 Jendela Tanpa Tumpang Tindih)
1. **Syarat Kelayakan Jendela (*Eligible Window*):**
   Sebuah jendela 2 jam $W_h$ hanya layak masuk ke `best_windows` apabila:
   ```sql
   window_score >= 50 AND window_is_capped = FALSE
   ```
2. **Aturan Urutan Prioritas (*Deterministic Tie-Breaker*):**
   Urutkan jendela layak berdasarkan:
   1. `window_score DESC`
   2. `metrics.rain_prob_pct ASC`
   3. `metrics.us_aqi ASC`
   4. `start_local ASC` (jendela lebih awal diutamakan bila nilai identik)
3. **Pemilihan Rank #1 & Rank #2 Anti-Tumpang-Tindih (`|h_2 - h_1| >= 2`):**
   - **Rank #1 (`rank: 1`):** Baris urutan pertama dari daftar jendela layak.
   - **Rank #2 (`rank: 2`):** Baris urutan tertinggi berikutnya di daftar jendela layak yang **tidak beririsan jam** dengan Rank #1, yakni memenuhi syarat:
     ```sql
     ABS(h_candidate - h_rank1) >= 2
     -- Setara dengan: ABS(EXTRACT(EPOCH FROM (w2.hour_slot_utc - w1.hour_slot_utc))) >= 7200
     ```
   - Jika tidak ada jendela layak kedua yang terpisah minimal 2 jam dari Rank #1, `best_windows_json` hanya berisi **1 elemen** (`[rank_1]`).

### 5.3 Penentuan `decision_status` & `least_risk_window` (`EC-01`)

| Kondisi Evaluasi Jendela pada Horison Target | Nilai `decision_status` | Isi `best_windows_json` | Isi `least_risk_window_json` |
| :--- | :--- | :--- | :--- |
| Ada jendela layak dan `rank1.comfort_score >= 75` | **`"ideal"`** | Array `1..2` jendela terbaik | `NULL` (`null` di JSON API) |
| Ada jendela layak dan `50 <= rank1.comfort_score <= 74` | **`"compromise"`** | Array `1..2` jendela terbaik | `NULL` (`null` di JSON API) |
| **Nol** jendela layak (semua kandidat `< 50` atau `window_is_capped = TRUE`) | **`"no_ideal_window"`** | Array kosong `[]` | **1 objek** jendela paling minim risiko |

**Aturan Pemilihan `least_risk_window` (hanya saat `decision_status = 'no_ideal_window'`):**
Dari seluruh kandidat jendela 2 jam aktif pada horison tersebut, pilih tepat **1 jendela** dengan urutan:
1. `window_is_capped ASC` (`FALSE` lebih diutamakan daripada `TRUE`)
2. `window_score DESC`
3. `metrics.rain_prob_pct ASC`
4. `metrics.us_aqi ASC`
5. `start_local ASC`

Teks `reason_text` khusus pada objek `least_risk_window`:
- Ambil kalimat penghambat slot yang lebih ringan dari kedua jam penyusunnya (tanpa awalan `"Hindari dulu: "`), lalu awali dengan `"Celah paling minim risiko bila terpaksa keluar, tetap waspada "` (contoh: `"Celah paling minim risiko bila terpaksa keluar, tetap waspada peluang hujan tinggi."`).

### 5.4 Pembentukan `avoid_windows` (Penggabungan Blok Jam Buruk / *Gaps-and-Islands*)
1. Tandai setiap slot 1 jam aktif (`is_active_window = TRUE` pada horison tanggal sasaran) sebagai **jam buruk** apabila:
   ```sql
   comfort_score < 45 OR is_safety_capped = TRUE
   ```
2. Gabungkan slot-slot jam buruk yang bersebelahan langsung (`local_hour` berurutan tanpa jeda, misalnya `11:00`, `12:00`, `13:00`) menjadi satu rentang utuh:
   - `start_local`: `LPAD(MIN(local_hour)::TEXT, 2, '0') || ':00'` (contoh: `"11:00"`).
   - `end_local`: `LPAD((MAX(local_hour) + 1)::TEXT, 2, '0') || ':00'` (contoh: `"14:00"`).
   - `worst_score`: `MIN(comfort_score)` di dalam blok tersebut.
   - `reason_text`: `hour_reason_text` milik jam dengan `comfort_score` terendah di dalam blok tersebut (jika seri, jam lebih awal).
3. Urutkan blok gabungan berdasarkan `worst_score ASC`, lalu durasi blok `DESC`, lalu `start_local ASC`, dan ambil maksimal **2 blok** (`LIMIT 2`). Jika tidak ada jam buruk, kembalikan `[]`.

---

## 6. Pohon Keputusan Deterministik Kalimat Alasan (`hour_reason_text`)

### 6.1 Deteksi Tren Membaik 3 Jam Sebelumnya (`LAG 3 Jam >= 15%`)
Sebelum merangkai kalimat, hitung nilai 3 jam sebelumnya pada partisi `(city_slug, activity)` terurut `hour_slot_utc`:

```sql
LAG(pm25_ugm3, 3)       OVER (PARTITION BY city_slug, activity ORDER BY hour_slot_utc) AS pm25_lag3,
LAG(apparent_temp_c, 3) OVER (PARTITION BY city_slug, activity ORDER BY hour_slot_utc) AS temp_lag3
```

Dua bendera tren membaik (`BOOLEAN`) hanya menyala apabila nilai 3 jam lalu cukup signifikan (mencegah klaim palsu ketika `PM2.5` turun dari `5.0` ke `4.0` yang sudah sama-sama bersih) dan turun minimal **`15%`**:
- **`air_improving_3h`:**
  ```sql
  (pm25_lag3 IS NOT NULL AND pm25_lag3 >= 15.0
   AND ((pm25_lag3 - pm25_ugm3) / pm25_lag3) >= 0.15)
  ```
- **`temp_cooling_3h`:**
  ```sql
  (temp_lag3 IS NOT NULL AND temp_lag3 >= 28.0
   AND ((temp_lag3 - apparent_temp_c) / temp_lag3) >= 0.15)
  ```

### 6.2 Label Konteks Waktu (`time_tag`) & Kamus Frasa Baku 5 Faktor
Label waktu lokal (`time_tag` dari `local_hour`):
- `5 <= local_hour <= 10` -> `'pagi'`
- `11 <= local_hour <= 14` -> `'siang'`
- `15 <= local_hour <= 18` -> `'sore'`
- Selain itu (`19..23` atau `0..4`) -> `'malam'`

Urutan indeks prioritas seri faktor baku (*canonical factor tie-break order*):
**`1. air` -> `2. temp` -> `3. rain` -> `4. uv` -> `5. wind`**

| Kode Faktor (`f`) | Frasa Positif (`pos_phrase`, saat $S_f \ge 75$) | Frasa Waspada Kompromi (`caution_phrase`, saat $S_f < 75$) | Frasa Penghambat Berat (`blocker_phrase`, saat hindari/cap) |
| :--- | :--- | :--- | :--- |
| **`air`** | Jika `air_improving_3h`: `"polusi {time_tag} menurun"`<br>Jika tidak: `"udara {time_tag} bersih"` | `"udara agak berkabut polusi"` | `"polusi udara pekat"` |
| **`temp`** | Jika `temp_cooling_3h`: `"suhu mulai teduh"`<br>Jika tidak: `"suhu terasa sejuk"` | `"udara terasa agak gerah"` | `"suhu terasa menyengat"` |
| **`rain`** | `"cuaca cerah minim hujan"` | `"ada potensi gerimis"` | `"peluang hujan tinggi"` |
| **`uv`** | `"sinar UV masih ramah"` | `"terik UV mulai naik"` | `"paparan UV sangat terik"` |
| **`wind`** | `"angin bertiup nyaman"` | `"angin cukup kencang"` | `"angin jalanan kencang"` |

### 6.3 Algoritma 3 Cabang Perakitan `hour_reason_text`

```mermaid
flowchart TD
    A["Input: Sub-Skor S_f, Bobot w_f, comfort_score, is_safety_capped"] --> B{"is_safety_capped = TRUE\natau comfort_score < 50?"}
    B -->|"Ya (Cabang 1: Hindari)"| C["Pilih Faktor Pemicu Cap atau S_f < 55\nUrutkan: Pemicu Cap Dulu, lalu Penalti w_f * (100 - S_f) DESC"]
    C --> D["Rangkai 1 atau 2 blocker_phrase:\n'Hindari dulu: {b1} [& {b2}].'"]
    B -->|"Tidak"| E{"comfort_score >= 75?"}
    E -->|"Ya (Cabang 2: Ideal)"| F["Ambil Faktor dengan S_f >= 75\nUrutkan Kontribusi w_f * S_f DESC"]
    F --> G["Rangkai 1 atau 2 pos_phrase:\n'{Kapital(p1)} [& {p2}].'"]
    E -->|"Tidak: 50..74 (Cabang 3: Kompromi)"| H["Positif Terbaik: Prioritas S_f >= 75 lalu w_f * S_f DESC\nWaspada Terberat (f != p_best): S_f < 75 urut w_f * (100 - S_f) DESC"]
    H --> I["Rangkai Kalimat Kompromi:\n'{Kapital(p_best)}, namun {caution_worst}.'"]
```

Rincian aturan tiap cabang:
1. **Cabang 1: Kondisi Hindari (`is_safety_capped = TRUE` atau `comfort_score < 50`):**
   - Kumpulkan kandidat faktor yang memicu *Safety Cap* aktif (`aqi_cap -> air`, `rain_cap -> rain`, `wind_cap -> wind`) **atau** memiliki sub-skor $S_f < 55.0$. (Jika semua $S_f \ge 55.0$ namun skor akhir `< 50`, ambil 1 faktor dengan penalti tertimbang $P_f = w_f \times (100 - S_f)$ terbesar).
   - Urutkan kandidat dengan kunci: `(apakah_pemicu_cap DESC, w_f * (100.0 - S_f) DESC, urutan_baku_faktor ASC)`.
   - Jika terdapat `>= 2` kandidat: `"Hindari dulu: " || blocker_1 || " & " || blocker_2 || "."`
   - Jika hanya `1` kandidat: `"Hindari dulu: " || blocker_1 || "."`
2. **Cabang 2: Kondisi Ideal (`comfort_score >= 75` dan `is_safety_capped = FALSE`):**
   - Kumpulkan seluruh faktor dengan $S_f \ge 75.0$, urutkan berdasarkan kontribusi tertimbang `(w_f * S_f DESC, urutan_baku_faktor ASC)`.
   - Kapitalkan huruf pertama frasa urutan ke-1 (`UPPER(LEFT(p1, 1)) || SUBSTRING(p1, 2)`).
   - Jika terdapat `>= 2` kandidat: `Kapital(p1) || " & " || p2 || "."`
   - Jika hanya `1` kandidat: `Kapital(p1) || "."`
3. **Cabang 3: Kondisi Kompromi (`50 <= comfort_score <= 74` dan `is_safety_capped = FALSE`):**
   - Pilih **1 faktor positif terbaik (`p_best`)** dari kelima faktor dengan urutan: `((S_f >= 75.0) DESC, w_f * S_f DESC, urutan_baku_faktor ASC)`.
   - Pilih **1 faktor catatan waspada (`c_worst`, dengan `f != p_best`)** dari faktor yang memiliki $S_f < 75.0$ (jika tidak ada, dari faktor tersisa `f != p_best` dengan $S_f$ terendah), diurutkan berdasarkan penalti tertimbang `(w_f * (100.0 - S_f) DESC, urutan_baku_faktor ASC)`.
   - Rangkai: `Kapital(p_best) || ", namun " || caution_worst || "."`

### 6.4 Pola Kueri CTE SQL Utuh Siap Pakai di `dbt` (`DuckDB`)

Berikut pola implementasi SQL bebas UDF eksternal menggunakan `UNNEST` array faktor di `DuckDB` yang menghasilkan `comfort_score` dan `hour_reason_text` 100% identik dengan spesifikasi di atas:

```sql
WITH env_with_lags AS (
    SELECT
        e.city_slug,
        a.activity,
        a.w_air, a.w_temp, a.w_rain, a.w_uv, a.w_wind,
        e.hour_slot_utc,
        e.hour_local_label,
        e.local_date,
        e.local_hour,
        (e.local_hour BETWEEN 5 AND 20) AS is_active_window,
        e.data_source_type,
        e.apparent_temp_c,
        e.temp_c,
        e.pm25_ugm3,
        COALESCE(
            e.us_aqi,
            CAST(FLOOR(
                CASE
                    WHEN e.pm25_ugm3 <= 0.0   THEN 0.0
                    WHEN e.pm25_ugm3 <= 12.0  THEN (50.0 / 12.0) * e.pm25_ugm3
                    WHEN e.pm25_ugm3 <= 35.4  THEN 50.0 + ((e.pm25_ugm3 - 12.0) / 23.4) * 50.0
                    WHEN e.pm25_ugm3 <= 55.4  THEN 100.0 + ((e.pm25_ugm3 - 35.4) / 20.0) * 50.0
                    WHEN e.pm25_ugm3 <= 150.4 THEN 150.0 + ((e.pm25_ugm3 - 55.4) / 95.0) * 50.0
                    WHEN e.pm25_ugm3 <= 250.4 THEN 200.0 + ((e.pm25_ugm3 - 150.4) / 100.0) * 100.0
                    ELSE LEAST(500.0, 300.0 + ((e.pm25_ugm3 - 250.4) / 250.0) * 200.0)
                END + 0.5
            ) AS SMALLINT)
        ) AS us_aqi,
        e.rain_prob_pct,
        e.precip_mm,
        e.uv_index,
        e.wind_kmh,
        LAG(e.pm25_ugm3, 3) OVER (
            PARTITION BY e.city_slug, a.activity ORDER BY e.hour_slot_utc
        ) AS pm25_lag3,
        LAG(e.apparent_temp_c, 3) OVER (
            PARTITION BY e.city_slug, a.activity ORDER BY e.hour_slot_utc
        ) AS temp_lag3
    FROM silver_city_hourly_env e
    CROSS JOIN dim_activities a
),
scored_base AS (
    SELECT
        *,
        CASE
            WHEN local_hour BETWEEN 5 AND 10  THEN 'pagi'
            WHEN local_hour BETWEEN 11 AND 14 THEN 'siang'
            WHEN local_hour BETWEEN 15 AND 18 THEN 'sore'
            ELSE 'malam'
        END AS time_tag,
        (pm25_lag3 IS NOT NULL AND pm25_lag3 >= 15.0
         AND ((pm25_lag3 - pm25_ugm3) / pm25_lag3) >= 0.15) AS air_improving_3h,
        (temp_lag3 IS NOT NULL AND temp_lag3 >= 28.0
         AND ((temp_lag3 - apparent_temp_c) / temp_lag3) >= 0.15) AS temp_cooling_3h,
        -- 5 Sub-skor (2 desimal)
        FLOOR((CASE
            WHEN us_aqi <= 50  THEN 100.0
            WHEN us_aqi <= 100 THEN 100.0 - 0.8 * (us_aqi - 50.0)
            WHEN us_aqi <= 150 THEN 60.0 - 0.7 * (us_aqi - 100.0)
            WHEN us_aqi <  200 THEN 25.0 - 0.5 * (us_aqi - 150.0)
            ELSE 0.0
        END) * 100.0 + 0.5) / 100.0 AS s_air,
        FLOOR((CASE
            WHEN apparent_temp_c BETWEEN 22.0 AND 27.0 THEN 100.0
            WHEN apparent_temp_c > 27.0 AND apparent_temp_c < 38.0 THEN 100.0 * (38.0 - apparent_temp_c) / 11.0
            WHEN apparent_temp_c >= 38.0 THEN 0.0
            WHEN apparent_temp_c >= 14.0 AND apparent_temp_c < 22.0 THEN 100.0 - 5.0 * (22.0 - apparent_temp_c)
            ELSE GREATEST(0.0, 60.0 - 7.5 * (14.0 - apparent_temp_c))
        END) * 100.0 + 0.5) / 100.0 AS s_temp,
        FLOOR((CASE
            WHEN precip_mm > 2.0 OR rain_prob_pct >= 85 THEN 0.0
            WHEN rain_prob_pct <= 15 THEN 100.0
            ELSE 100.0 * (85.0 - rain_prob_pct) / 70.0
        END) * 100.0 + 0.5) / 100.0 AS s_rain,
        FLOOR((CASE
            WHEN uv_index <= 2.0 THEN 100.0
            WHEN uv_index <= 5.0 THEN 100.0 - (20.0 / 3.0) * (uv_index - 2.0)
            WHEN uv_index <= 7.0 THEN 80.0 - 15.0 * (uv_index - 5.0)
            WHEN uv_index <= 8.0 THEN 50.0 - 25.0 * (uv_index - 7.0)
            WHEN uv_index < 11.0 THEN 25.0 * (11.0 - uv_index) / 3.0
            ELSE 0.0
        END) * 100.0 + 0.5) / 100.0 AS s_uv,
        FLOOR((CASE
            WHEN wind_kmh < 5.0   THEN GREATEST(0.0, 85.0 + 3.0 * wind_kmh)
            WHEN wind_kmh <= 18.0 THEN 100.0
            WHEN wind_kmh < 40.0  THEN 100.0 * (40.0 - wind_kmh) / 22.0
            ELSE 0.0
        END) * 100.0 + 0.5) / 100.0 AS s_wind,
        -- Pemicu Safety Cap
        (activity IN ('olahraga_lari', 'santai_keluarga') AND us_aqi >= 155) AS aqi_cap,
        (rain_prob_pct >= 70 OR precip_mm > 2.0)                             AS rain_cap,
        (activity = 'komuter_motor' AND wind_kmh >= 35.0)                    AS wind_cap
    FROM env_with_lags
)
SELECT
    city_slug,
    activity,
    hour_slot_utc,
    s_air, s_temp, s_rain, s_uv, s_wind,
    FLOOR((w_air * s_air + w_temp * s_temp + w_rain * s_rain + w_uv * s_uv + w_wind * s_wind) * 100.0 + 0.5) / 100.0 AS base_score,
    (aqi_cap OR rain_cap OR wind_cap) AS is_safety_capped,
    CASE
        WHEN aqi_cap AND rain_cap  THEN 'aqi_and_rain'
        WHEN aqi_cap               THEN 'aqi_unhealthy'
        WHEN rain_cap AND wind_cap THEN 'rain_and_wind'
        WHEN rain_cap              THEN 'rain_high'
        WHEN wind_cap              THEN 'wind_strong'
        ELSE NULL
    END AS safety_cap_reason,
    CAST(FLOOR(LEAST(
        FLOOR((w_air * s_air + w_temp * s_temp + w_rain * s_rain + w_uv * s_uv + w_wind * s_wind) * 100.0 + 0.5) / 100.0,
        CASE
            WHEN aqi_cap               THEN 30.0
            WHEN rain_cap OR wind_cap  THEN 35.0
            ELSE 100.0
        END
    ) + 0.5) AS SMALLINT) AS comfort_score
FROM scored_base;
```

---

## 7. Kontrak Pengujian Otomatis dengan `golden_test_vectors.json`

Berkas pendamping `docs/product/golden_test_vectors.json` menyimpan **11 skenario uji acuan mesin** yang terdiri atas:
1. **`hourly_vectors` (`GTV-01` s.d. `GTV-09`, 9 skenario per jam):** Menguji normalisasi 5 sub-skor, konversi `PM2.5 -> US AQI`, diferensiasi bobot 3 mode aktivitas pada input identik (`GTV-04` vs `GTV-05` untuk `AC-02`), keempat variasi *Safety Cap* (`aqi_unhealthy`, `rain_high` peluang `>= 70%`, `rain_high` curah `> 2.0 mm`, `wind_strong`), kondisi buruk tanpa *Safety Cap* (`comfort_score < 50`), serta pemicu kalimat tren 3 jam `LAG >= 15%`.
2. **`daily_window_vectors` (`DWV-01` & `DWV-02`, 2 skenario agregasi jendela harian):**
   - `DWV-01` (`jayapura`, `WIT`, akses malam `21:15 WIT` -> `horizon_mode = 'besok'`): Menguji pergeseran ke tanggal `H+1`, pemilihan 2 `best_windows` tanpa tumpang tindih (`|h_2 - h_1| >= 2`), serta penggabungan jam buruk bersebelahan menjadi `avoid_windows`.
   - `DWV-02` (`denpasar`, `WITA`, hari hujan dan polusi seharian -> `decision_status = 'no_ideal_window'`): Menguji pengosongan `best_windows = []` dan pemilihan `least_risk_window` sesuai `EC-01` dan `AC-04`.

Pada **Fase 2**, baik pengujian `dbt test` di `pipeline/` maupun `pytest` di `pipeline/tests/` wajib memuat `docs/product/golden_test_vectors.json` secara langsung dan memverifikasi kecocokan `100%` (toleransi `0` pada bilangan bulat dan boolean, `<= 0.01` pada sub-skor desimal, dan kesamaan teks persis pada `hour_reason_text` / `reason_text`).
