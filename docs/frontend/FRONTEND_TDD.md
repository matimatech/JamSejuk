# Dokumen Rancangan Teknis Frontend (`FRONTEND_TDD.md`)

- **Nama Produk:** JamSejuk (*"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*)
- **Versi Dokumen:** `1.0.0` (Fase 1 - *Docs-First Gate*)
- **Status Dokumen:** Terkunci sebagai Acuan Implementasi `frontend/` pada Fase 2
- **Pemilik Dokumen:** Full-Stack Developer
- **Dokumen Acuan Hulu:**
  1. `docs/product/PRD.md` (`FR-01` s.d. `FR-07`, `NFR-01` s.d. `NFR-05`, `EC-01` s.d. `EC-06`, `AC-01` s.d. `AC-06`)
  2. `docs/architecture/ARCHITECTURE.md` (`ADR-001`, `ADR-002`, `ADR-003`, strategi cache 3 lapis)
  3. `docs/architecture/API_CONTRACT.md` (Kontrak JSON `/api/v1/*` & skema tabel saji)
  4. `docs/growth/BRAND_AND_SEO_SPEC.md` (Token warna WCAG AA, SEO 9 kota anti-bentrok servis AC, & tata letak kartu OG `1200x630`)

---

## 1. Arsitektur Rute Next.js App Router, Stack, & Konfigurasi Desain

### 1.1 Pilihan Tumpukan Teknologi (*Frontend Stack*)
Karena perhitungan skor kenyamanan (`0-100`), uji mutu sensor fisik vs model area, dan penyusunan kalimat alasan (`reason_text`) sudah tuntas di pipa analitik `dbt` serta disajikan matang oleh `FastAPI`, aplikasi `frontend/` dirancang setipis dan secepat mungkin:

| Lapisan | Teknologi & Pustaka Baku | Peran Teknis di JamSejuk V1 |
| :--- | :--- | :--- |
| **Kerangka Web** | `Next.js` (App Router, `Node.js v22`) | Menyediakan *Server-Side Rendering* (SSR) bebas kedip di `/`, *Incremental Static Regeneration* (ISR) di `/kota/[slug]`, serta rute Edge `/api/og`. |
| **Bahasa & Tipe** | `TypeScript 5` (`strict: true`) | Mengunci kontrak JSON `API_CONTRACT.md` secara statis agar perubahan *field* langsung terdeteksi saat kompilasi. |
| **Gaya & Token Visual** | `Tailwind CSS` | Tata letak *mobile-first* (`360px - 390px`) menggunakan token warna resmi JamSejuk yang memenuhi rasio kontras WCAG AA (`>= 4.5:1`). |
| **Sinkronisasi Data Klien** | `SWR` (~4 KB) + `fetch` bawaan | Menyimpan cache respons per kombinasi `(city_slug, activity)` di memori browser agar perpindahan pil mode terasa instan (`< 50 ms` saat tab diklik ulang). |
| **Ikon Antarmuka** | `lucide-react` (*tree-shakable*) | Ikon ringan untuk lari, motor, keluarga, awan/hujan, sensor, info *tooltip*, dan tombol bagikan tanpa membebani ukuran bundel JS. |
| **Generator Kartu WA** | `next/og` (`ImageResponse` / Satori) | Merender kartu gambar PNG `1200 x 630 px` langsung di Edge/memori dalam `< 200 ms` tanpa browser *headless* (`ADR-002`). |
| **Pengujian Otomatis** | `Vitest` + `React Testing Library` + `Playwright` | Menguji fungsi penyimpanan `localStorage`, aturan zona waktu kota tujuan, *optimistic rollback*, dan kriteria lulus `AC-01` s.d. `AC-06`. |

> **Daftar Pustaka yang Dilarang di V1 (Pencegahan *Bloat*):** Dilarang memasang Redux/Zustand (state aplikasi cukup dikelola di satu komponen induk + `SWR`), pustaka grafik kanvas berat seperti Chart.js/Recharts (pita `hourly_strip` cukup memakai balok CSS Flexbox), `html2canvas` di browser ponsel, pustaka pemformat tanggal berat seperti Moment.js, maupun SDK autentikasi.

### 1.2 Struktur Direktori `frontend/` pada Monorepo
```text
frontend/
├── package.json
├── next.config.ts
├── tsconfig.json
├── postcss.config.mjs
├── vitest.config.ts
├── public/
│   └── fonts/                           # Font lokal ringan (Plus Jakarta Sans / Inter TTF untuk next/og)
├── src/
│   ├── app/
│   │   ├── layout.tsx                   # Kerangka HTML bahasa "id", font, warna dasar #F4F8FA
│   │   ├── globals.css                  # Variabel CSS token warna resmi JamSejuk
│   │   ├── page.tsx                     # [SSR] Beranda "/" baca cookie jamsejuk_city & jamsejuk_mode
│   │   ├── not-found.tsx                # Halaman 404 ramah bila slug kota di luar 9 kota V1
│   │   ├── sitemap.ts                   # [ISR 900s] Peta situs "/" + 9 rute "/kota/{slug}"
│   │   ├── robots.ts                    # Mengizinkan "/", "/kota/", dan "/api/og"
│   │   ├── kota/
│   │   │   └── [slug]/
│   │   │       └── page.tsx             # [ISR revalidate=900] Halaman SEO publik tiap kota + JSON-LD
│   │   └── api/
│   │       └── og/
│   │           └── route.tsx            # [Edge] ImageResponse 1200x630 PNG (?city=&activity=&slot=)
│   ├── components/
│   │   ├── workspace/
│   │   │   ├── DecisionWorkspace.tsx    # ["use client"] Pengendali state kota, mode, SWR, & sinkronisasi storage
│   │   │   ├── TopContextBar.tsx        # ["use client"] Header merek, pemilih kota, & 3 pil mode aktivitas
│   │   │   ├── CitySelectorSheet.tsx    # ["use client"] Pemilih 9 kota V1 lengkap dengan label WIB/WITA/WIT
│   │   │   └── ActivityPillTabs.tsx     # ["use client"] Tab 1-ketuk: olahraga_lari, komuter_motor, santai_keluarga
│   │   ├── decision/
│   │   │   ├── FreshnessBanner.tsx      # [UI] Pita kuning stale_warning (120-360 mnt)
│   │   │   ├── StaleCriticalCard.tsx    # ["use client"] Layar perlindungan tenang (> 360 mnt) + tombol muat ulang
│   │   │   ├── HorizonBadge.tsx         # [UI] Lencana "Hari Ini" vs "Rekomendasi Besok" (>= 21:00 lokal)
│   │   │   ├── HeroDecisionCard.tsx     # [UI] Percabangan visual ideal / compromise / no_ideal_window
│   │   │   ├── WindowScoreCard.tsx      # [UI] Kartu Jendela Terbaik #1 & #2 beserta metrik ringkas
│   │   │   ├── LeastRiskCard.tsx        # [UI] Subkartu "Jam Paling Minim Risiko" saat hari buruk seharian
│   │   │   ├── AvoidWindowsBox.tsx      # [UI] Blok peringatan tenang rentang jam yang sebaiknya dihindari
│   │   │   ├── DataSourceBadge.tsx      # [UI] Lencana jujur sensor_fisik vs estimasi_model + jam lokal
│   │   │   └── HourlyStripSection.tsx   # [UI] Deretan balok skor jam aktif (FR-07)
│   │   ├── actions/
│   │   │   ├── ShareScheduleButton.tsx  # ["use client"] Web Share API sinkron + fallback wa.me + salin teks
│   │   │   ├── OneClickFeedbackBox.tsx  # ["use client"] Optimistic UI < 50ms, kunci 48 jam, & rollback gagal
│   │   │   └── MetricTooltip.tsx        # ["use client"] Popover penjelasan awam 1 kalimat ramah sentuhan HP
│   │   └── seo/
│   │       ├── CityJsonLd.tsx           # [Server] Script JSON-LD WebPage + BreadcrumbList + City
│   │       └── CityInternalLinks.tsx    # [Server] Navigasi kaki antar 9 kota V1 untuk perayapan Googlebot
│   ├── lib/
│   │   ├── constants.ts                 # Daftar baku 9 kota V1, 3 mode aktivitas, & nilai default
│   │   ├── api-client.ts                # Fungsi fetch server & browser ke FastAPI (/api/v1/*)
│   │   ├── storage.ts                   # Baca/tulis jamsejuk_pref_v1, jamsejuk_fb_locks_v1 (prune >48j), & cookie
│   │   ├── share-formatter.ts           # Pembentuk URL & teks berbagi cadangan bebas jeda jaringan
│   │   └── microcopy.ts                 # Kamus teks UI & tooltip (diselaraskan dengan MICROCOPY_AND_CONTENT_GUIDE.md)
│   └── types/
│       └── api.ts                       # Kontrak TypeScript 1:1 terhadap API_CONTRACT.md
└── tests/
    ├── unit/
    │   ├── storage.test.ts              # Uji baca/tulis preferensi, cookie, & pembersihan kunci > 48 jam
    │   ├── timezone-guard.test.ts       # Uji anti-konversi zona waktu browser pada WIB/WITA/WIT
    │   └── feedback-state.test.ts       # Uji optimistic lock < 50ms & rollback saat HTTP 5xx/jaringan putus
    └── e2e/
        └── mvp-acceptance.spec.ts       # Uji skenario AC-01 s.d. AC-06
```

### 1.3 Spesifikasi Tiga Rute Utama & Pendukung SEO

```mermaid
flowchart TD
    subgraph Browser["1. Permintaan Pengunjung / Bot"]
        U1["Buka Beranda '/'"]
        U2["Buka '/kota/[slug]' (Google / Link WA)"]
        U3["Bot WhatsApp / X Meminta '/api/og'"]
    end

    subgraph NextServer["2. Next.js App Router"]
        R1["app/page.tsx (SSR Dinamis Baca Cookie)"]
        R2["app/kota/[slug]/page.tsx (ISR revalidate = 900)"]
        R3["app/api/og/route.tsx (Edge ImageResponse 1200x630)"]
    end

    subgraph FastAPI["3. Backend Pelayan Baca (Port 8000)"]
        A1["GET /api/v1/cities"]
        A2["GET /api/v1/cities/{slug}/recommendations"]
        A3["GET /api/v1/cities/{slug}/share-meta"]
    end

    U1 --> R1
    U2 --> R2
    U3 --> R3
    R1 --> A1
    R1 --> A2
    R2 --> A1
    R2 --> A2
    R2 --> A3
    R3 --> A3
```

#### A. Rute Beranda Utama: `src/app/page.tsx` (SSR Bebas Kedip / *Zero-Flicker*)
- **Mode Render:** *Dynamic Server-Side Rendering* (membaca `await cookies()` dari `next/headers`).
- **Resolusi Konteks Awal di Server:**
  1. Baca cookie `jamsejuk_city`; validasi terhadap himpunan 9 `CitySlug` baku. Jika kosong atau tidak sah, gunakan `"jakarta"`.
  2. Baca cookie `jamsejuk_mode`; validasi terhadap himpunan 3 `ActivityMode` baku. Jika kosong atau tidak sah, gunakan `"olahraga_lari"`.
  3. Ambil `GET /api/v1/cities` dan `GET /api/v1/cities/{city}/recommendations?activity={mode}` secara paralel (`Promise.all`) menggunakan URL internal backend.
- **Dampak UX (`NFR-01` & `AC-01`):** HTML pertama yang tiba di layar ponsel pengunjung berulang sudah langsung memuat kota (misalnya `makassar`) dan mode (`komuter_motor`) pilihannya. Tidak ada kedipan kota `jakarta` selama 1 detik (*zero hydration mismatch* dan *Cumulative Layout Shift* `CLS = 0`).

#### B. Rute Halaman Publik Kota (Programmatic SEO): `src/app/kota/[slug]/page.tsx`
- **Mode Render:** *Incremental Static Regeneration* dengan `export const revalidate = 900` (15 menit), selaras dengan Lapis 1 strategi cache `ARCHITECTURE.md`.
- **Pembangkitan Rute Baku (`generateStaticParams`):** Mengembalikan 9 `slug` resmi (`jakarta`, `bandung`, `surabaya`, `yogyakarta`, `semarang`, `medan`, `denpasar`, `makassar`, `jayapura`). Permintaan ke slug di luar daftar (misalnya `/kota/atlantis`) wajib memanggil `notFound()` sehingga mengembalikan status HTTP `404` yang bersih.
- **Metadata SEO & Open Graph (`generateMetadata`):**
  - Memanggil `GET /api/v1/cities/{slug}/share-meta?activity={resolvedActivity}` dengan `next: { revalidate: 900 }`.
  - Memasang `<title>`, `<meta name="description">`, Open Graph (`1200x630`, `image/png`, `locale: id_ID`), serta Twitter Card (`summary_large_image`).
  - **Aturan Canonical Ketat (`BRAND_AND_SEO_SPEC.md` Bab 2.4.B):** Tag `<link rel="canonical">` selalu dikunci bersih ke `${NEXT_PUBLIC_SITE_URL}/kota/${slug}` walaupun pengunjung membuka tautan dengan parameter `?activity=komuter_motor&slot=2026121615`.
- **Resolusi Interaksi di Klien pada `/kota/[slug]` (`FR-01`):**
  - Kota awal pada layar selalu mengikuti `slug` pada URL halaman tersebut (tidak ditimpa oleh `jamsejuk_pref_v1`).
  - Mode aktivitas awal memakai query `?activity=` bila ada dan valid; jika tidak ada, `DecisionWorkspace` membaca `jamsejuk_pref_v1` / cookie pengguna (atau bawaan `olahraga_lari`) dan menyegarkan data rekomendasi via `SWR` bila berbeda dari bawaan ISR.
  - Menyertakan komponen `<CityJsonLd />` (`WebPage` + `BreadcrumbList` + `City` pada properti `about`, **tanpa** `LocalBusiness` / `HVACBusiness`) dan `<CityInternalLinks />` di bagian bawah halaman.

#### C. Rute Kartu Gambar Bagikan: `src/app/api/og/route.tsx`
- **Lingkungan Eksekusi:** Next.js Edge Runtime (`export const runtime = "edge"`), mengembalikan `ImageResponse` (`1200 x 630 px`, `Content-Type: image/png`).
- **Parameter Kueri:**
  - `city`: `CitySlug` (bawaan `"jakarta"` jika kosong).
  - `activity`: `ActivityMode` (bawaan `"olahraga_lari"` jika kosong/tidak sah).
  - `slot`: `YYYYMMDDHH` (contoh `2026121615`), berfungsi sebagai pemecah cache (*cache-buster*) pratinjau WhatsApp setiap pergantian jam.
- **Header HTTP Cache:** `Cache-Control: public, max-age=900, s-maxage=900, stale-while-revalidate=2700`.
- **Tata Letak & Tiga Varian Visual (`BRAND_AND_SEO_SPEC.md` Bab 3.2):**
  - Margin zona aman `64 px` di keempat sisi (area konten inti `1072 x 502 px`).
  - Varian `ideal`: Kotak skor kanan hijau (`latar #DCFCE7`, `teks #15803D`, label `"Ideal"`), tajuk utama `"JAM PALING NYAMAN"`.
  - Varian `compromise`: Kotak skor kanan amber (`latar #FEF3C7`, `teks #B45309`, label `"Cukup Nyaman"`), tajuk utama `"OPSI PALING LUMAYAN"`.
  - Varian `no_ideal_window`: Dilarang menulis *"Jam Terbaik"*; tajuk peringatan merah tenang (`#B91C1C` di atas `#FEE2E2`) `"TIDAK ADA JENDELA IDEAL HARI INI"`, menampilkan jam `least_risk_window` dengan kotak skor netral (`latar #E2E8F0`, `teks #334155`, label `"Minim Risiko"`).
- **Jaring Pengaman Anti-500 (*Graceful Fallback Card*):**
  - Panggilan `fetch` ke `/api/v1/cities/{city}/share-meta` dibatasi *timeout* `1500 ms`.
  - Apabila backend sedang tidak terjangkau, `city` tidak dikenal, atau data berada dalam kondisi darurat, `/api/og` **wajib tetap mengembalikan HTTP `200 OK` (`image/png`)** berisi kartu statis cadangan berlogo **JamSejuk**, nama kota terformat rapi, slogan *"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*, serta ajakan *"Ketuk tautan untuk cek jadwal terbaru"*.

#### D. Konfigurasi Variabel Lingkungan & Token Warna Tailwind
- **Variabel Lingkungan (`frontend/`):**
  - `NEXT_PUBLIC_API_BASE_URL`: URL dasar FastAPI untuk panggilan dari browser pengunjung (lokal: `http://localhost:8000/api/v1`).
  - `INTERNAL_API_BASE_URL` *(opsional)*: URL internal container-ke-container saat dijalankan di `docker-compose` (misalnya `http://backend:8000/api/v1`); bila tidak disetel, kode server otomatis memakai `NEXT_PUBLIC_API_BASE_URL`.
  - `NEXT_PUBLIC_SITE_URL`: Origin kanonikal situs untuk SEO, `sitemap.xml`, dan tautan kartu WhatsApp (lokal: `http://localhost:3000`, produksi: `https://jamsejuk.id`).
- **Pemetaan Token Warna Baku (`src/app/globals.css` -> Tailwind):**
  - `canvas`: `#F4F8FA` | `surface`: `#FFFFFF`
  - `brand-primary`: `#0F766E` | `brand-soft`: `#CCFBF1`
  - `ink-primary`: `#0F172A` | `ink-muted`: `#475569`
  - `status-ideal-fg`: `#15803D` | `status-ideal-bg`: `#DCFCE7`
  - `status-compromise-fg`: `#B45309` | `status-compromise-bg`: `#FEF3C7`
  - `status-caution-fg`: `#B91C1C` | `status-caution-bg`: `#FEE2E2`
  - `status-neutral-fg`: `#334155` | `status-neutral-bg`: `#E2E8F0`
  - `freshness-warn-fg`: `#92400E` | `freshness-warn-bg`: `#FEF9C3`

---

## 2. Sketsa ASCII Wireframe Mobile-First (`360px - 390px`) Seluruh State Layar

Seluruh tata letak dirancang untuk jangkauan satu ibu jari di ponsel dengan target pembacaan keputusan utama `< 10 detik` tanpa menggulir layar pada bagian kartu inti. *(Angka pada sketsa di bawah merupakan contoh ilustrasi mengacu pada `API_CONTRACT.md`.)*

### 2.1 Kondisi Normal (`decision_status = "ideal"` & `"compromise"`)
Pada status `compromise` (`50 <= comfort_score <= 74`), struktur kotak tetap sama namun lencana skor berganti warna ke amber (`#FEF3C7` / `#B45309`) dengan label status `"Cukup Nyaman"` dan tajuk kartu `"OPSI JAM CUKUP NYAMAN #1"`.

```text
+----------------------------------------------+
| JamSejuk                 [ Bandung (WIB) v ] |
+----------------------------------------------+
| [(*) Olahraga/Lari] [ Komuter ] [ Keluarga ] |
+----------------------------------------------+
| HARI INI (Rab, 16 Des)       Zona Kota: WIB  |
|                                              |
| +------------------------------------------+ |
| | JENDELA TERBAIK #1        [ Skor 86/100 ]| |
| | 16:00 - 18:00 WIB              ( Ideal ) | |
| | "Suhu mulai teduh & polusi sore menurun."| |
| |------------------------------------------| |
| | Terasa 26.4C (?) | AQI 58 (?) | Hujan 10%| |
| | PM2.5 15.2 (?)   | UV 1.8 (?) | 12 km/j  | |
| +------------------------------------------+ |
|                                              |
| +------------------------------------------+ |
| | PILIHAN KEDUA #2          [ Skor 81/100 ]| |
| | 06:00 - 08:00 WIB                        | |
| | "Udara pagi bersih & sinar UV masih..."  | |
| +------------------------------------------+ |
|                                              |
| +------------------------------------------+ |
| | [!] JAM SEBAIKNYA DIHINDARI              | |
| | 11:00 - 14:00 WIB        (Skor terendah: | |
| | "Hindari dulu: suhu siang menyengat &    | |
| |  peluang hujan tinggi."             32)  | |
| +------------------------------------------+ |
|                                              |
| [o] Sensor Fisik Darat (OpenAQ) + Open-Meteo |
|     Diperbarui pukul 15:04 WIB (18 mnt lalu) |
+----------------------------------------------+
| [   Bagikan Kartu Jadwal ke WhatsApp  ->   ] |
+----------------------------------------------+
| Sedang di luar? Apakah jam ini terasa nyaman?|
|    [ (+) Nyaman ]        [ (-) Kurang Pas ]  |
+----------------------------------------------+
| Perbandingan Skor Per Jam (Geser Mendatar ->)|
| +-------+  +-------+  +-------+  +-------+   |
| | 16:00 |  | 17:00 |  | 18:00 |  | 19:00 |   |
| |  88   |  |  84   |  |  76   |  |  71   |   |
| | 26.6C |  | 26.2C |  | 25.4C |  | 24.9C |   |
| +-------+  +-------+  +-------+  +-------+   |
+----------------------------------------------+
| Jadwal Kota Lain: Jakarta • Surabaya • Bali  |
+----------------------------------------------+
```
*(Catatan `EC-02` Fallback Sensor: Saat `data_source.type === "estimasi_model"` atau `fallback_active === true`, baris lencana sumber otomatis berubah ikon menjadi `[~]` dengan teks `badge_text` dari API, misalnya `"Estimasi Model Area (Open-Meteo)"` beserta tombol `(?)` penjelas awam tanpa memunculkan pesan error.)*

### 2.2 Kondisi Hari Buruk Seharian (`EC-01`: `decision_status = "no_ideal_window"`)
Ketika seluruh jendela aktif memiliki skor `< 50` atau terkena *safety cap*, API mengirim `best_windows: []` dan mengisi `least_risk_window`. Antarmuka **dilarang keras** menampilkan tajuk *"Jendela Terbaik"*:

```text
+----------------------------------------------+
| HARI INI (Rab, 16 Des)       Zona Kota: WIB  |
|                                              |
| +------------------------------------------+ |
| | [!] TIDAK ADA JENDELA IDEAL DI LUAR      | |
| |     HARI INI                             | |
| | Cuaca atau kualitas udara kurang ramah   | |
| | sepanjang hari. Sebaiknya pilih          | |
| | aktivitas di dalam ruang dulu.           | |
| +------------------------------------------+ |
|                                              |
| +------------------------------------------+ |
| | JAM PALING MINIM RISIKO   [ Skor 41/100 ]| |
| | (Jika Terpaksa Keluar)    (Minim Risiko) | |
| | 05:00 - 07:00 WIB                        | |
| | "Peluang hujan paling rendah meski udara | |
| |  masih cukup lembap."                    | |
| |------------------------------------------| |
| | Terasa 27.8C (?) | AQI 112 (?)| Hujan 45%| |
| +------------------------------------------+ |
+----------------------------------------------+
```

### 2.3 Kondisi Pita Peringatan Data Terlambat Ringan (`EC-03`: `freshness.status = "stale_warning"`)
Muncul tepat di bawah `TopContextBar` saat `120 <= freshness.age_minutes <= 360` (2 sampai 6 jam). Kartu keputusan dari prakiraan 48 jam terakhir tetap disajikan:

```text
+----------------------------------------------+
| [!] Data terakhir diperbarui 3 jam lalu      |
|     (12:04 WIB). Prakiraan masih berlaku,    |
|     namun waspadai perubahan cuaca mendadak. |
+----------------------------------------------+
```

### 2.4 Kondisi Layar Perlindungan Data Terlambat Kritis (`EC-03`: `freshness.status = "stale_critical"`)
Aktif saat `freshness.age_minutes > 360` (`> 6 jam`) atau ketika pemanggilan data awal gagal tanpa cadangan segar. Angka skor presisi (`0-100`) dan kotak `OneClickFeedbackBox` **disembunyikan** agar tidak menyesatkan keputusan pengguna maupun mengotori tabel feedback:

```text
+----------------------------------------------+
| JamSejuk                 [ Bandung (WIB) v ] |
+----------------------------------------------+
| [(*) Olahraga/Lari] [ Komuter ] [ Keluarga ] |
+----------------------------------------------+
| +------------------------------------------+ |
| | (i) PEMBARUAN JADWAL SEDANG TERTUNDA     | |
| |                                          | |
| | Data cuaca & udara Bandung belum         | |
| | diperbarui lebih dari 6 jam              | |
| | (terakhir: 08:04 WIB).                   | |
| |                                          | |
| | Kami menyembunyikan skor sementara agar  | |
| | kamu tidak salah mengambil jadwal keluar.| |
| |                                          | |
| |      [  Muat Ulang Jadwal Sekarang  ]    | |
| +------------------------------------------+ |
+----------------------------------------------+
```

### 2.5 Indikator Horison Malam (`EC-04`: Jam Lokal Kota `>= 21:00` -> `horizon.mode = "besok"`)
Saat jam lokal di kota tujuan mencapai `>= 21:00` (misalnya pukul `21:15 WIT` di Jayapura padahal pengunjung di Jakarta baru pukul `19:15 WIB`), lencana horison di atas kartu utama berubah menjadi penanda kontras tinggi:

```text
+----------------------------------------------+
| [>> REKOMENDASI BESOK • Kam, 17 Des <<]      |
| Jam aktif hari ini di Jayapura sudah usai.   |
| Berikut jadwal terbaik untuk esok hari (WIT):|
+----------------------------------------------+
```

---

## 3. Pohon Hierarki Komponen & Kontrak TypeScript (`API_CONTRACT.md` 1:1)

### 3.1 Pembagian Batas Server Component vs Client Component
Untuk menjaga *First Load JS* tetap ramping (`< 110 KB` terkompresi) dan mempercepat *Time-to-Interactive* di ponsel kelas menengah:

```mermaid
flowchart TD
    S1["app/page.tsx atau app/kota/[slug]/page.tsx (Server Component)"] --> S2["CityJsonLd & CityInternalLinks (Server Component - 0 KB JS Klien)"]
    S1 --> C1["DecisionWorkspace ('use client' - Pemilik State Interaktif)"]
    C1 --> C2["TopContextBar ('use client')"]
    C2 --> C2A["CitySelectorSheet ('use client')"]
    C2 --> C2B["ActivityPillTabs ('use client')"]
    C1 --> P1["FreshnessBanner (Komponen UI Murni)"]
    C1 --> C3["StaleCriticalCard ('use client' - Tombol Retry SWR)"]
    C1 --> P2["HeroDecisionCard (Komponen UI Murni)"]
    P2 --> P2A["HorizonBadge"]
    P2 --> P2B["WindowScoreCard (Rank #1 & #2) + MetricTooltip ('use client')"]
    P2 --> P2C["LeastRiskCard (Hanya saat no_ideal_window)"]
    P2 --> P2D["AvoidWindowsBox"]
    P2 --> P2E["DataSourceBadge + MetricTooltip ('use client')"]
    C1 --> C4["ShareScheduleButton ('use client')"]
    C1 --> C5["OneClickFeedbackBox ('use client')"]
    C1 --> P3["HourlyStripSection (Komponen UI Murni - Scroll CSS)"]
```

- **Tanggung Jawab Server Component (`page.tsx`, `CityJsonLd`, `CityInternalLinks`):** Mengambil payload awal `cities` dan `recommendations` (ditambah `share-meta` pada halaman kota) di server, menyusun metadata `<head>`, dan menyerahkan `initialCities` + `initialRecommendation` sebagai *props* serialisasi JSON ke `DecisionWorkspace`.
- **Tanggung Jawab Client Component (`DecisionWorkspace` dan anak interaktifnya):** Mengelola perpindahan kota/mode tanpa muat ulang halaman penuh (*soft transition* via `SWR`), menyinkronkan `localStorage` + *cookie*, membuka/menutup *tooltip* sentuh, mengeksekusi Web Share API dalam konteks ketukan aktif, serta menjalankan *optimistic lock* tombol feedback.

### 3.2 Kontrak TypeScript Interface 1:1 (`src/types/api.ts`)
Setiap nama properti, tipe angka, maupun nilai literal di bawah ini dipetakan tepat `1:1` terhadap `docs/architecture/API_CONTRACT.md` tanpa pengubahan penamaan (*no camelCase renaming* pada payload API agar bebas bug pemetaan):

```typescript
// src/types/api.ts

export type CitySlug =
  | "jakarta"
  | "bandung"
  | "surabaya"
  | "yogyakarta"
  | "semarang"
  | "medan"
  | "denpasar"
  | "makassar"
  | "jayapura";

export type ActivityMode =
  | "olahraga_lari"
  | "komuter_motor"
  | "santai_keluarga";

export type TimezoneIANA =
  | "Asia/Jakarta"
  | "Asia/Makassar"
  | "Asia/Jayapura";

export type TimezoneLabel = "WIB" | "WITA" | "WIT";

export type DataSourceType = "sensor_fisik" | "estimasi_model";

export type DecisionStatus = "ideal" | "compromise" | "no_ideal_window";

export type FreshnessStatus = "fresh" | "stale_warning" | "stale_critical";

export type HorizonMode = "hari_ini" | "besok";

// 1. GET /api/v1/cities
export interface CityListItem {
  slug: CitySlug;
  name: string;
  province: string;
  timezone: TimezoneIANA;
  tz_label: TimezoneLabel;
  active_source: DataSourceType;
  active_station_count: number;
}

export interface CitiesListResponse {
  updated_at_utc: string;
  default_city_slug: CitySlug;
  cities: CityListItem[];
}

// 2. GET /api/v1/cities/{city_slug}/recommendations
export interface CitySummary {
  slug: CitySlug;
  name: string;
  province: string;
  timezone: TimezoneIANA;
  tz_label: TimezoneLabel;
}

export interface HorizonInfo {
  mode: HorizonMode;
  label: string;
  target_date_local: string; // Format 'YYYY-MM-DD' lokal kota tujuan
}

export interface FreshnessInfo {
  updated_at_utc: string;
  updated_at_local: string;
  updated_time_short: string; // Contoh: '15:04 WIB' (tampilkan apa adanya!)
  age_minutes: number;
  status: FreshnessStatus;
}

export interface DataSourceInfo {
  type: DataSourceType;
  fallback_active: boolean;
  badge_text: string;
}

export interface WindowMetrics {
  apparent_temp_c: number;
  us_aqi: number;
  pm25_ugm3: number;
  rain_prob_pct: number;
  uv_index: number;
  wind_kmh: number;
}

export interface BestWindowItem {
  rank: 1 | 2;
  start_local: string;      // Format 'HH:MM' lokal kota tujuan
  end_local: string;        // Format 'HH:MM' lokal kota tujuan
  hour_slot_utc: string;    // Kunci ISO UTC untuk idempotency feedback
  comfort_score: number;    // 0..100
  reason_text: string;
  metrics: WindowMetrics;
}

export interface LeastRiskWindowItem {
  rank?: number;
  start_local: string;
  end_local: string;
  hour_slot_utc: string;
  comfort_score: number;
  reason_text: string;
  metrics: WindowMetrics;
}

export interface AvoidWindowItem {
  start_local: string;
  end_local: string;
  worst_score: number;
  reason_text: string;
}

export interface HourlyStripItem {
  hour_local: string;       // Format 'HH:MM' lokal kota tujuan
  hour_slot_utc: string;
  comfort_score: number;
  is_safety_capped: boolean;
  apparent_temp_c: number;
  us_aqi: number;
  rain_prob_pct: number;
}

export interface RecommendationResponse {
  city: CitySummary;
  activity: ActivityMode;
  horizon: HorizonInfo;
  freshness: FreshnessInfo;
  data_source: DataSourceInfo;
  decision_status: DecisionStatus;
  best_windows: BestWindowItem[];
  least_risk_window: LeastRiskWindowItem | null;
  avoid_windows: AvoidWindowItem[];
  hourly_strip: HourlyStripItem[];
}

// 3. GET /api/v1/cities/{city_slug}/share-meta
export interface SeoMetadataPayload {
  title: string;
  description: string;
  canonical_path: string;
}

export interface ShareCardPayload {
  og_image_path: string;
  headline_window: string;
  headline_score: number;
  headline_reason: string;
  avoid_summary: string | null;
  source_badge: string;
  whatsapp_text: string;
}

export interface ShareMetaResponse {
  city_slug: CitySlug;
  city_name: string;
  tz_label: TimezoneLabel;
  activity: ActivityMode;
  activity_label: string;
  decision_status: DecisionStatus;
  slot_version: string;     // Format 'YYYYMMDDHH'
  seo: SeoMetadataPayload;
  share_card: ShareCardPayload;
}

// 4. POST /api/v1/feedback
export interface FeedbackCreateRequest {
  city_slug: CitySlug;
  activity: ActivityMode;
  hour_slot_utc: string;
  is_comfortable: boolean;
  displayed_score: number;
  data_source_type: DataSourceType;
  anon_client_id: string;
}

export interface FeedbackCreateResponse {
  recorded: boolean;
  duplicate_ignored: boolean;
  feedback_id?: string | null;
  message: string;
}

// 5. Standar Error Envelope
export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
  };
}
```

### 3.3 Aturan Keras Zona Waktu Kota Tujuan (`NFR-03` & `EC-05`)
Pengunjung di Jakarta (`WIB`, `UTC+7`) sangat mungkin mengecek jadwal perjalanan ke Denpasar (`WITA`, `UTC+8`) atau Jayapura (`WIT`, `UTC+9`). Oleh karena itu, seluruh kode `frontend/` wajib mematuhi **Aturan Anti-Konversi Jam Browser**:
1. **Dilarang keras** mem-parsing `hour_slot_utc` atau `updated_at_utc` menggunakan `new Date(...).getHours()` atau `toLocaleTimeString()` tanpa penguncian eksplisit `timeZone: city.timezone` untuk ditampilkan ke layar.
2. **Gunakan String Jam Lokal Matang dari API:**
   - Rentang jendela: tampilkan langsung `` `${window.start_local} - ${window.end_local} ${data.city.tz_label}` `` (menghasilkan `"16:00 - 18:00 WIT"` apa adanya di perangkat zona waktu mana pun).
   - Cap jam pembaruan: tampilkan langsung `data.freshness.updated_time_short` (misalnya `"15:04 WIT"`).
   - Pita jam aktif: tampilkan langsung `item.hour_local`.
   - Tanggal horison: format string `YYYY-MM-DD` dari `data.horizon.target_date_local` secara murni berbasis pemisahan teks `[year, month, day]` ke nama bulan Indonesia tanpa melewati pergeseran jam tengah malam UTC pada objek `Date`.
3. **Fungsi Tunggal `hour_slot_utc` di Klien:** Hanya dipakai sebagai kunci teknis *idempotent* pada `POST /api/v1/feedback` dan kunci `jamsejuk_fb_locks_v1`.

---

## 4. Alur State Tanpa Login: `localStorage`, Cookie, Feedback 1-Klik, & Berbagi WA

### 4.1 Kontrak Skema `localStorage` & Cookie Sinkronisasi

#### A. Kunci Preferensi Pengguna: `jamsejuk_pref_v1`
Disimpan di `window.localStorage` untuk mengingat konteks terakhir dan menyediakan UUID perangkat anonim (*Zero-PII* sesuai `NFR-02`):

```typescript
export interface JamSejukStoredPrefV1 {
  version: 1;
  city_slug: CitySlug;
  activity: ActivityMode;
  anon_client_id: string; // UUID v4 acak via crypto.randomUUID()
  updated_at_ms: number;
}
```
*(Contoh isi di browser)*:
```json
{
  "version": 1,
  "city_slug": "makassar",
  "activity": "komuter_motor",
  "anon_client_id": "b7e2c1a0-94f1-4c3d-8a21-55f901e2d3c4",
  "updated_at_ms": 1797494640000
}
```

#### B. Kunci Pengunci Feedback Anti-Spam: `jamsejuk_fb_locks_v1` (`EC-06`)
Menyimpan peta kunci komposit `"{city_slug}:{activity}:{hour_slot_utc}"` beserta waktu penguncian agar entri berusia **`> 48 jam` (`172.800.000 ms`)** dibersihkan otomatis:

```typescript
export interface FeedbackLockEntry {
  is_comfortable: boolean;
  locked_at_ms: number;
}

export interface JamSejukFeedbackLocksV1 {
  version: 1;
  locks: Record<string, FeedbackLockEntry>; // key: `${city_slug}:${activity}:${hour_slot_utc}`
}
```
*(Contoh isi di browser)*:
```json
{
  "version": 1,
  "locks": {
    "bandung:olahraga_lari:2026-12-16T09:00:00Z": {
      "is_comfortable": true,
      "locked_at_ms": 1797498000000
    }
  }
}
```

**Algoritma Pembersihan Otomatis (`pruneExpiredFeedbackLocks`):**
Setiap kali `storage.ts` membaca atau menulis `jamsejuk_fb_locks_v1`, fungsi memfilter seluruh entri di dalam `locks` dan membuang setiap kunci yang memenuhi `Date.now() - entry.locked_at_ms > 48 * 60 * 60 * 1000`, lalu menyimpan ulang objek bersihnya. Bila browser berada dalam mode privat ekstrem yang memblokir `localStorage` (`QuotaExceededError` / `SecurityError`), pembungkus `try/catch` jatuh dengan aman ke penyimpanan memori sesi (`Map` di RAM tab) tanpa mematahkan tampilan aplikasi.

#### C. Sinkronisasi Cookie Ringan untuk SSR Bebas Kedip
Setiap kali pengguna memilih kota atau mengganti pil aktivitas di UI:
1. Perbarui `jamsejuk_pref_v1` di `localStorage` (mempertahankan `anon_client_id` yang sudah ada, atau membangkitkan UUID v4 baru jika belum ada).
2. Tulis dua cookie non-rahasia berumur 1 tahun:
   - `document.cookie = "jamsejuk_city=${city}; Path=/; Max-Age=31536000; SameSite=Lax"`
   - `document.cookie = "jamsejuk_mode=${activity}; Path=/; Max-Age=31536000; SameSite=Lax"`
3. **Kasus Pemulihan Cookie Terhapus:** Jika pada kunjungan ke `/` cookie telah terhapus namun `jamsejuk_pref_v1` di `localStorage` masih menyimpan kota berbeda, `useEffect` di `DecisionWorkspace` menulis ulang kedua cookie tersebut dan memicu `SWR` memuat kota tersimpan.

### 4.2 Mesin State *Optimistic UI* Tombol Feedback 1-Klik (`< 50 ms`) & Rollback

```mermaid
sequenceDiagram
    participant U as Pengguna (HP)
    participant UI as OneClickFeedbackBox
    participant LS as localStorage (jamsejuk_fb_locks_v1)
    participant API as FastAPI (POST /api/v1/feedback)

    Note over UI,LS: Saat kartu tampil: prune kunci > 48 jam & cek lockKey slot aktif
    U->>UI: Ketuk "Nyaman" (atau "Kurang Pas")
    UI->>LS: Simpan lockKey seketika (< 50 ms)
    UI-->>U: Ubah tombol jadi "Terima kasih, penilaianmu tercatat!"
    UI->>API: POST /api/v1/feedback (JSON payload + anon_client_id)
    alt Sukses (201 Created atau 200 duplicate_ignored)
        API-->>UI: Konfirmasi sukses
        Note over UI,LS: Pertahankan kunci di localStorage
    else Gagal (Jaringan putus / Timeout 5s / HTTP 429 / 5xx)
        API-->>UI: Respons gagal / NetworkError
        UI->>LS: Rollback! Hapus lockKey dari jamsejuk_fb_locks_v1
        UI-->>U: Pulihkan 2 tombol + pesan tenang "Koneksi terputus, ketuk lagi untuk mengirim"
    end
```

- **Aturan Penentuan Slot Target Feedback (`targetSlot`):**
  - Jika `decision_status` bernilai `"ideal"` atau `"compromise"`, gunakan `best_windows[0].hour_slot_utc` dan `displayed_score = best_windows[0].comfort_score`.
  - Jika `decision_status` bernilai `"no_ideal_window"`, gunakan `least_risk_window.hour_slot_utc` dan `displayed_score = least_risk_window.comfort_score`.
  - Jika `freshness.status === "stale_critical"` (atau objek jendela target `null`), komponen `OneClickFeedbackBox` tidak dirender.

### 4.3 Alur Berbagi Kartu Jadwal (Web Share API Sinkron + Fallback `wa.me`)
Browser seluler modern (Safari iOS dan Chrome Android) mewajibkan `navigator.share()` dipanggil **langsung secara sinkron di dalam gestur ketukan pengguna**; melakukan `await fetch(...)` sebelum memanggil `navigator.share()` akan membatalkan izin gestur (`NotAllowedError`).

Untuk menjamin keberhasilan 100% di ponsel maupun laptop:
1. **Prapemuatan / Pembentukan Sinkron Tanpa Jeda:**
   - `DecisionWorkspace` mengambil data ringan `GET /api/v1/cities/{city_slug}/share-meta?activity={activity}` melalui `SWR` di latar belakang bersamaan dengan tampilnya kartu (dan memiliki fungsi pembentuk cadangan deterministik `buildFallbackSharePayload(recommendation)` di `src/lib/share-formatter.ts` yang mengikuti templat persis `BRAND_AND_SEO_SPEC.md` Bab 3.3 jika `share-meta` belum selesai dimuat).
2. **Saat Tombol `[ Bagikan Kartu Jadwal ke WhatsApp ]` Diketuk:**
   - **Jalur 1 (Ponsel dengan `typeof navigator.share === "function"`):**
     Panggil langsung `navigator.share({ title: seo.title, text: share_card.whatsapp_text })` (catatan: `whatsapp_text` dari kontrak API sudah memuat URL lengkap dengan `?activity=...&slot=...` di baris terakhir, sehingga tidak terjadi penggandaan tautan di ruang obrolan WhatsApp). Jika pengguna menutup panel berbagi (`err.name === "AbortError"`), abaikan dengan tenang tanpa menampilkan pesan galat.
   - **Jalur 2 (Desktop / Browser Tanpa Web Share API):**
     Buka `https://wa.me/?text=${encodeURIComponent(share_card.whatsapp_text)}` di tab baru (`noopener,noreferrer`), serta tampilkan tombol pendamping kecil **`[ Salin Ringkasan ]`** (`navigator.clipboard.writeText`) dengan umpan balik *"Tersalin!"* selama 2 detik untuk kemudahan berbagi ke Telegram, X, atau IG Story.

---

## 5. Rencana Pengujian & Kriteria Kesiapan Build Frontend untuk Fase 2

### 5.1 Matriks Pengujian Otomatis Frontend terhadap Kriteria PRD

| Kode Uji | Jenis Uji | Berkas / Target Pengujian | Skenario & Hasil Wajib Lulus (Pemetaan PRD) |
| :--- | :--- | :--- | :--- |
| **`FE-UT-01`** | Unit (`Vitest`) | `tests/unit/storage.test.ts` | Memastikan `jamsejuk_pref_v1` membangkitkan UUID v4 sekali saja, menulis cookie `jamsejuk_city` & `jamsejuk_mode`, serta `pruneExpiredFeedbackLocks()` menghapus entri `> 48 jam` dan mempertahankan entri `< 48 jam` (`FR-01`, `NFR-02`, `EC-06`). |
| **`FE-UT-02`** | Unit (`Vitest`) | `tests/unit/timezone-guard.test.ts` | Mensimulasikan sistem berzona `UTC` dan `Asia/Jakarta` yang merender payload kota `jayapura` (`WIT`) dan `denpasar` (`WITA`); teks jam di DOM wajib tetap `"06:00 - 08:00 WIT"` dan `"15:04 WITA"` tanpa pergeseran 1-2 jam (`NFR-03`, `EC-05`, `AC-05`). |
| **`FE-UT-03`** | Komponen (`RTL`) | `tests/unit/decision-states.test.ts` | Memverifikasi 5 cabang tampilan: (1) `ideal` hijau, (2) `compromise` amber, (3) `no_ideal_window` merah tenang tanpa kata *"Jendela Terbaik"* + munculnya `LeastRiskCard`, (4) pita kuning `stale_warning`, dan (5) layar `stale_critical` yang menyembunyikan skor serta kotak feedback (`EC-01` s.d. `EC-04`, `AC-03`, `AC-04`). |
| **`FE-UT-04`** | Komponen (`RTL`) | `tests/unit/feedback-state.test.ts` | Klik tombol `"Nyaman"` mengunci tombol dalam `< 50 ms` dan menulis `jamsejuk_fb_locks_v1`; simulasi respons `503` dari `fetch` melepas kunci kembali (*rollback*) dan memunculkan pesan coba lagi (`FR-06`, `AC-06`). |
| **`FE-E2E-01`** | Integrasi / E2E | `tests/e2e/mvp-acceptance.spec.ts` | Menguji sesi bersih `/` -> tampil `jakarta` + `olahraga_lari` -> ganti ke `makassar` + `komuter_motor` -> reload halaman -> tetap `makassar` + `komuter_motor` tanpa kedip (`AC-01`, `AC-02`). |
| **`FE-E2E-02`** | Integrasi SEO & OG | `tests/e2e/mvp-acceptance.spec.ts` | Memverifikasi `GET /kota/bandung?activity=komuter_motor` memiliki `<link rel="canonical" href=".../kota/bandung">`, skema JSON-LD tanpa `LocalBusiness`, serta `GET /api/og?city=bandung&activity=olahraga_lari&slot=2026121615` mengembalikan HTTP `200` dengan `Content-Type: image/png` termasuk saat backend dimatikan (kartu fallback anti-500) (`FR-05`, `AC-06`). |

### 5.2 Anggaran Performa & Aksesibilitas (*Performance & A11y Budget*)
1. **Kecepatan Muat (`NFR-01`):** *Largest Contentful Paint* (LCP) `< 2,5 detik` pada profil jaringan seluler 4G; ukuran bundel JavaScript halaman utama `< 110 KB` (gzip).
2. **Stabilitas Visual:** *Cumulative Layout Shift* (CLS) `< 0,02` (tinggi minimum kartu utama dipesan tetap dan preferensi dibaca dari cookie saat SSR).
3. **Kecepatan Kartu OG (`ADR-002`):** Eksekusi hangat `/api/og` `< 200 ms`.
4. **Aksesibilitas Layar Sentuh Luar Ruang:** Ukuran area sentuh seluruh tombol interaktif (pemilih kota, 3 pil aktivitas, ikon `(?)` *tooltip*, tombol WA, tombol feedback) minimal **`44 x 44 px`**, menggunakan elemen `<button>` semantik berlabel `aria-pressed` / `aria-expanded`, dan rasio kontras teks minimal **`4.5:1`** (WCAG AA) agar tetap jelas di bawah terik matahari.

### 5.3 Daftar Periksa Kesiapan Eksekusi Fase 2 (*Phase 2 Build Readiness Checklist*)
Sebelum dan selama pembangunan kode produksi di `frontend/` pada Fase 2:
- [x] Kontrak endpoint dan nama *field* JSON terkunci di `docs/architecture/API_CONTRACT.md`.
- [x] Aturan produk, 9 kota V1, 3 kode aktivitas baku, dan 6 *edge cases* terkunci di `docs/product/PRD.md`.
- [x] Token palet warna, templat `<title>`/`<meta>`, skema JSON-LD, tata letak OG `1200x630`, dan templat teks WhatsApp terkunci di `docs/growth/BRAND_AND_SEO_SPEC.md`.
- [ ] Penyelarasan teks kamus *tooltip* final pada `src/lib/microcopy.ts` mengikuti `docs/ux-copy/MICROCOPY_AND_CONTENT_GUIDE.md` setelah dikunci oleh Technical Writer & Docs.
- [ ] Inisialisasi proyek Next.js di `C:\Users\LENOVO\sandbox\portfolio\JamSejuk\frontend` menggunakan lingkungan `Node.js v22.23.2` lokal (`C:\Users\LENOVO\AppData\Local\hermes\node\`), diikuti kelulusan `npm run typecheck`, `npm run lint`, `npm run test`, dan `npm run build` tanpa satu pun peringatan tipe.
