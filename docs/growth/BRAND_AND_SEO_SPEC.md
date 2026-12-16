# Spesifikasi Identitas Merek, Programmatic SEO, & Kartu Berbagi (`BRAND_AND_SEO_SPEC.md`)

- **Nama Produk:** JamSejuk
- **Slogan Utama:** *"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*
- **Versi Dokumen:** `1.0.0` (Fase 1 - *Docs-First Gate*)
- **Status Dokumen:** Terkunci sebagai Acuan Lintas Tim (`backend/`, `frontend/`, & `docs/ux-copy/`)
- **Pemilik Dokumen:** Product Marketing & Growth
- **Acuan Terkait:** `docs/product/PRD.md`, `docs/architecture/ARCHITECTURE.md`, `docs/architecture/API_CONTRACT.md`

---

## 1. Identitas & Positioning Merek JamSejuk

### 1.1 Posisi Unik Merek (*Brand Positioning*)
**JamSejuk** memposisikan diri sebagai **asisten penentu jadwal aktivitas luar ruang** untuk warga kota Indonesia, bukan aplikasi ramalan cuaca pasif dan bukan alat pemantau polusi bernuansa medis. Nilai intinya terangkum dalam satu janji cepat: mengubah gabungan data cuaca (`Open-Meteo`) dan kualitas udara (`OpenAQ v3` + cadangan model) menjadi **1 sampai 2 pilihan jam paling nyaman hari ini atau besok** dalam kurang dari 10 detik tanpa login.

* **Pengguna Sasaran V1:**
  1. Pelari & pesepeda rekreasional (`olahraga_lari`)
  2. Pekerja komuter bermotor (`komuter_motor`)
  3. Orang tua & keluarga muda (`santai_keluarga`)
* **Pembeda Utama di Pasar Indonesia:**
  * Bukan sekadar angka suhu mentah (yang sering menipu di pagi lembap tropis) dan bukan indeks polusi teknis tanpa konteks aksi.
  * Jujur terhadap asal data (*Sensor Fisik Darat* vs *Estimasi Model Area*) dan jujur bila kondisi luar ruang sedang buruk seharian (`no_ideal_window`).

### 1.2 Tagline Utama & Tagline Turunan per Mode Aktivitas

| Cakupan | Kode Baku | Tagline Resmi | Fokus Nilai yang Ditekankan |
| :--- | :--- | :--- | :--- |
| **Utama Produk** | `-` | *"Cari jam paling sejuk dan nyaman sebelum keluar rumah"* | Janji keputusan waktu keluar rumah yang ringan dan praktis. |
| **Olahraga / Lari** | `olahraga_lari` | *"Pilih jam paling segar dan teduh buat lari atau gowes hari ini."* | Kebersihan udara untuk napas intens dan suhu terasa yang aman. |
| **Komuter Motor** | `komuter_motor` | *"Atur jam berangkat paling aman dari hujan deras dan angin kencang."* | Menggeser jam jalan 30 sampai 60 menit agar perjalanan tetap nyaman. |
| **Santai / Keluarga** | `santai_keluarga` | *"Temukan waktu paling adem dan ramah anak untuk jalan santai di luar."* | Keseimbangan udara layak hirup, suhu teduh, bebas hujan, dan UV rendah. |

### 1.3 Nada Suara (*Tone of Voice*)
Seluruh teks antarmuka, metadata SEO, dan kartu berbagi wajib menjaga empat karakter bahasa berikut:

1. **Ramah & Membumi:** Gunakan Bahasa Indonesia percakapan sehari-hari yang rapi (seperti teman sekota yang sigap membantu), bukan bahasa laporan BMKG atau jurnal ilmiah.
2. **Praktis & Berorientasi Keputusan:** Dahulukan *apa yang sebaiknya dilakukan* (jam berapa berangkat, jam berapa dihindari) baru diikuti angka pendukung ringkas.
3. **Tenang & Tidak Menakut-nakuti:** Hindari diksi medis/alarmis seperti *"berbahaya mematikan"*, *"darurat racun"*, *"sesak napas"*, atau *"waspada ekstrem"*. Saat kondisi buruk (`no_ideal_window`), gunakan kalimat tenang seperti *"Sebaiknya pilih aktivitas di dalam ruang dulu hari ini"*.
4. **Jujur & Transparan:** Jangan memaksakan label "Jam Terbaik" jika semua jam di bawah ambang aman (`< 50` atau kena *safety cap*), dan sebutkan secara terbuka jika data menggunakan *Estimasi Model Area* atau sedang terlambat diperbarui.

### 1.4 Panduan Palet Warna & Suasana Visual
Suasana visual JamSejuk mengusung tema **"Pagi Teduh & Langit Bersih"**: latar terang bersih agar mudah terbaca di bawah sinar matahari layar ponsel (`360px - 390px`), dengan kontras warna tegas antara kondisi **Ideal**, **Kompromi**, dan **Hari Buruk / Waspada** (memenuhi rasio kontras teks minimal `4.5:1` / WCAG AA).

| Peran Visual | Nama Token | Kode Warna (Hex) | Penggunaan Baku pada Antarmuka & Kartu OG |
| :--- | :--- | :---: | :--- |
| **Latar Halaman** | `bg-canvas` | `#F4F8FA` | Latar utama aplikasi (putih kebiruan sejuk, tidak menyilaukan). |
| **Permukaan Kartu** | `bg-surface` | `#FFFFFF` | Kartu keputusan utama, pemilih kota, dan strip jam aktif. |
| **Aksen Merek Utama** | `brand-primary` | `#0F766E` | Identitas logo **JamSejuk**, tombol utama, pil mode aktif (`Teal Sejuk`). |
| **Aksen Pendukung** | `brand-soft` | `#CCFBF1` | Latar lembut pil terpilih dan penanda visual ramah. |
| **Teks Utama** | `text-primary` | `#0F172A` | Angka jam, judul kota, dan skor utama agar tajam terbaca di luar ruang. |
| **Teks Sekunder** | `text-muted` | `#475569` | Keterangan sumber data, jam pembaruan, dan *tooltip* awam. |
| **Status `ideal` (`>= 75`)** | `status-ideal` | `#15803D` (teks) / `#DCFCE7` (latar) | Lencana & kartu jendela nyaman (`Skor >= 75`). |
| **Status `compromise` (`50-74`)** | `status-compromise` | `#B45309` (teks) / `#FEF3C7` (latar) | Lencana jendela cukup nyaman dengan catatan kondisi (*"Cukup Nyaman"*). |
| **Status `no_ideal_window` / Hindari** | `status-caution` | `#B91C1C` (teks) / `#FEE2E2` (latar) | Peringatan tenang hari buruk seharian & blok `avoid_windows`. |
| **Subkartu `least_risk_window`** | `status-neutral-alert` | `#334155` (teks) / `#E2E8F0` (latar) | Penanda *"Jam Paling Minim Risiko (Jika Terpaksa Keluar)"* agar tidak tertukar dengan kartu Ideal. |
| **Pita `stale_warning`** | `freshness-warn` | `#92400E` (teks) / `#FEF9C3` (latar) | Pita peringatan lembut saat usia data `120 - 360 menit`. |

---

## 2. Spesifikasi Programmatic SEO Halaman Kota (`/kota/[slug]`)

### 2.1 Strategi Anti-Bentrok Kata Kunci (Bebas Servis AC)
Kata `"sejuk"` di pencarian Google Indonesia memiliki risiko tinggi bersinggungan dengan bisnis pendingin ruangan (*servis AC, cuci AC, jual AC*). Untuk memastikan mesin pencari mengklasifikasikan JamSejuk sebagai **aplikasi jadwal cuaca & kualitas udara luar ruang**, seluruh halaman `/kota/[slug]` wajib menerapkan aturan berikut:

1. **Jangkar Konteks Wajib di `<title>` dan `<h1>`:** Kata `"JamSejuk"` selalu didampingi penanda konteks luar ruang seperti **"Cuaca & Kualitas Udara"**, **"Jam Terbaik Olahraga/Lari"**, **"Jadwal Nyaman Keluar Rumah"**, atau **"Komuter"**.
2. **Kata Kunci Ekor Panjang (*Long-Tail Intent*) yang Dibidik:**
   * Pola olahraga: *"jam aman lari pagi [kota] hari ini"*, *"kualitas udara [kota] buat olahraga"*, *"jam terbaik gowes [kota]"*.
   * Pola cuaca & polusi praktis: *"cek polusi udara dan hujan [kota] per jam"*, *"jam tidak hujan [kota] hari ini"*, *"jadwal nyaman keluar rumah [kota]"*.
3. **Daftar Kata yang Dihindari (*Negative Keywords*):** Dilarang memakai frasa seperti *"pendingin ruangan"*, *"mesin sejuk"*, *"pasang/servis"*, *"udara ruangan dingin"*, atau skema JSON-LD bertipe `LocalBusiness` / `HVACBusiness` yang bisa memicu sinyal jasa lokal AC.

### 2.2 Peta SEO Baku untuk 9 Kota V1
Setiap kota V1 memiliki halaman statis-berkala (*ISR `revalidate = 900`*) pada rute kanonikal `/kota/{city_slug}`. Zona waktu lokal wajib tampil eksplisit di judul dan ringkasan (`WIB`, `WITA`, `WIT`).

| No | `city_slug` | Kota & Provinsi | `tz_label` | URL Kanonikal Baku | Fokus Kata Kunci Lokal Utama | Contoh `<title>` saat Status `ideal` *(Contoh)* |
| :---: | :--- | :--- | :---: | :--- | :--- | :--- |
| 1 | `jakarta` | Jakarta, DKI Jakarta | `WIB` | `https://jamsejuk.id/kota/jakarta` | jam aman lari jakarta, kualitas udara jakarta hari ini | `JamSejuk Jakarta: Jam Nyaman Lari 06.00-08.00 WIB` |
| 2 | `bandung` | Bandung, Jawa Barat | `WIB` | `https://jamsejuk.id/kota/bandung` | jam terbaik lari bandung, cuaca dan udara bandung | `JamSejuk Bandung: Jam Nyaman Lari 16.00-18.00 WIB` |
| 3 | `surabaya` | Surabaya, Jawa Timur | `WIB` | `https://jamsejuk.id/kota/surabaya` | jam tidak panas surabaya, jam aman olahraga surabaya | `JamSejuk Surabaya: Jam Nyaman Lari 05.00-07.00 WIB` |
| 4 | `yogyakarta` | Yogyakarta, DIY | `WIB` | `https://jamsejuk.id/kota/yogyakarta` | jam nyaman gowes jogja, cuaca luar ruang yogyakarta | `JamSejuk Yogyakarta: Jam Nyaman Lari 06.00-08.00 WIB` |
| 5 | `semarang` | Semarang, Jawa Tengah | `WIB` | `https://jamsejuk.id/kota/semarang` | jam sejuk lari semarang, kualitas udara semarang | `JamSejuk Semarang: Jam Nyaman Lari 05.00-07.00 WIB` |
| 6 | `medan` | Medan, Sumatera Utara | `WIB` | `https://jamsejuk.id/kota/medan` | jam aman keluar rumah medan, cuaca udara medan hari ini | `JamSejuk Medan: Jam Nyaman Lari 06.00-08.00 WIB` |
| 7 | `denpasar` | Denpasar, Bali | `WITA` | `https://jamsejuk.id/kota/denpasar` | jam nyaman lari denpasar, cuaca uv denpasar hari ini | `JamSejuk Denpasar: Jam Nyaman Lari 06.00-08.00 WITA` |
| 8 | `makassar` | Makassar, Sulawesi Selatan | `WITA` | `https://jamsejuk.id/kota/makassar` | jam terbaik olahraga makassar, kualitas udara makassar | `JamSejuk Makassar: Jam Nyaman Lari 06.00-08.00 WITA` |
| 9 | `jayapura` | Jayapura, Papua | `WIT` | `https://jamsejuk.id/kota/jayapura` | jam nyaman luar ruang jayapura, cuaca jayapura hari ini | `JamSejuk Jayapura: Jam Nyaman Lari 06.00-08.00 WIT` |

*(Catatan domain: URL dasar menggunakan variabel lingkungan `NEXT_PUBLIC_SITE_URL` dengan nilai acuan bawaan `https://jamsejuk.id` sesuai `API_CONTRACT.md`.)*

### 2.3 Pola Templat Dinamis `<title>` & `<meta name="description">`
Templat ini dikonsumsi oleh `GET /api/v1/cities/{city_slug}/share-meta` dan `generateMetadata()` di Next.js App Router. Untuk menjaga keterbacaan di hasil pencarian Google, panjang `<title>` dibatasi **maksimal 60 karakter** dan `<meta name="description">` pada rentang **120 sampai 155 karakter**.

#### A. Pola `<title>` per `decision_status`
Variabel `{horizon_short}` bernilai `"Hari Ini"` (`horizon_mode = hari_ini`) atau `"Besok"` (`horizon_mode = besok`). Variabel `{activity_short}` bernilai `"Olahraga"` (`olahraga_lari`), `"Komuter"` (`komuter_motor`), atau `"Keluarga"` (`santai_keluarga`).

1. **`ideal` (`skor >= 75`):**
   * Pola: `JamSejuk {city_name} {horizon_short}: Jam Terbaik {activity_short} {start}-{end} {tz_label}`
   * *(Contoh `API_CONTRACT.md`)*: `JamSejuk Bandung Hari Ini: Jam Terbaik Olahraga 16.00-18.00 WIB`
2. **`compromise` (`50 <= skor <= 74`):**
   * Pola: `JamSejuk {city_name} {horizon_short}: Jam Cukup Nyaman {start}-{end} {tz_label}`
   * *(Contoh)*: `JamSejuk Jakarta Hari Ini: Jam Cukup Nyaman 06.00-08.00 WIB`
3. **`no_ideal_window` (hari buruk seharian):**
   * Pola: `JamSejuk {city_name} {horizon_short}: Cek Cuaca & Udara Luar Ruang`
   * *(Contoh)*: `JamSejuk Surabaya Hari Ini: Cek Cuaca & Udara Luar Ruang`

#### B. Pola `<meta name="description">` per `decision_status`
1. **`ideal`:**
   * Pola: `Skor kenyamanan {score}/100 ({reason_text}). Hindari {avoid_start}-{avoid_end} {tz_label}. Cek jadwal cuaca & udara luar ruang tanpa login.`
   * Jika `avoid_windows` kosong, ganti bagian tengah dengan: `Cocok untuk {activity_label} di luar ruang.`
2. **`compromise`:**
   * Pola: `Opsi paling lumayan pukul {start}-{end} {tz_label} (Skor {score}/100: {reason_text}). Cek kondisi cuaca & kualitas udara sebelum keluar rumah.`
3. **`no_ideal_window`:**
   * Pola: `Cuaca dan udara luar {city_name} kurang ideal seharian. Jika terpaksa keluar, pilih {least_start}-{least_end} {tz_label} (Skor {least_score}/100).`

### 2.4 Spesifikasi Open Graph, Canonical URL, `sitemap.xml`, & `robots.txt`

#### A. Open Graph & Twitter Card Meta Tags (`/kota/[slug]`)
```html
<link rel="canonical" href="https://jamsejuk.id/kota/{city_slug}" />
<meta property="og:type" content="website" />
<meta property="og:locale" content="id_ID" />
<meta property="og:site_name" content="JamSejuk" />
<meta property="og:title" content="{seo.title}" />
<meta property="og:description" content="{seo.description}" />
<meta property="og:url" content="https://jamsejuk.id/kota/{city_slug}" />
<meta property="og:image" content="https://jamsejuk.id/api/og?city={city_slug}&activity={activity}&slot={slot_version}" />
<meta property="og:image:width" content="1200" />
<meta property="og:image:height" content="630" />
<meta property="og:image:type" content="image/png" />
<meta property="og:image:alt" content="Jadwal jam paling nyaman di {city_name} versi JamSejuk" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="{seo.title}" />
<meta name="twitter:description" content="{seo.description}" />
<meta name="twitter:image" content="https://jamsejuk.id/api/og?city={city_slug}&activity={activity}&slot={slot_version}" />
```

#### B. Aturan Canonical URL
* Halaman utama `/` memiliki canonical `https://jamsejuk.id/`.
* Halaman kota `/kota/[slug]` selalu menunjuk ke `https://jamsejuk.id/kota/{city_slug}` meskipun URL dibuka dengan query string `?activity=komuter_motor` atau parameter UTM berbagi. Tujuannya agar sinyal indeksasi Google terkumpul di **10 URL inti** (`/` + 9 halaman kota) tanpa terpecah oleh duplikasi parameter.
* Saat pengguna mengklik tautan yang membawa `?activity=...` (misalnya hasil berbagi mode `komuter_motor`), antarmuka tetap merender mode tersebut untuk pengunjung serta menyusun tag `og:image` sesuai mode yang dibagikan, namun tag `<link rel="canonical">` tetap menunjuk bersih ke `/kota/{city_slug}`.

#### C. Spesifikasi `sitemap.xml` & `robots.txt`
* **`/sitemap.xml` (dibangkitkan dinamis di Next.js dengan `revalidate = 900`):**
  * Memuat `https://jamsejuk.id/` (`priority: 1.0`, `changeFrequency: "hourly"`)
  * Memuat seluruh 9 halaman kota `https://jamsejuk.id/kota/{city_slug}` (`priority: 0.9`, `changeFrequency: "hourly"`, `lastModified` diambil dari `updated_at_utc` `GET /api/v1/cities`).
* **`/robots.txt`:**
  ```text
  User-agent: *
  Allow: /
  Allow: /kota/
  Allow: /api/og
  Disallow: /api/v1/internal/

  Sitemap: https://jamsejuk.id/sitemap.xml
  ```
  *(Penting: `/api/og` wajib diizinkan agar bot pratinjau WhatsApp, Telegram, X, dan Googlebot dapat mengunduh gambar kartu PNG.)*

### 2.5 Skema JSON-LD Ringan (Per Halaman Kota)
Gunakan gabungan `WebPage` + `BreadcrumbList` + entitas `City` pada `about` agar mesin pencari memahami topik cuaca & kualitas udara kota tanpa menyalahartikan JamSejuk sebagai penyedia jasa fisik setempat:

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebPage",
      "@id": "https://jamsejuk.id/kota/bandung#webpage",
      "url": "https://jamsejuk.id/kota/bandung",
      "name": "JamSejuk Bandung Hari Ini: Jam Terbaik Olahraga 16.00-18.00 WIB",
      "description": "Rekomendasi jam paling nyaman beraktivitas di luar ruang untuk wilayah Bandung berdasarkan prakiraan cuaca dan kualitas udara per jam.",
      "inLanguage": "id-ID",
      "isPartOf": {
        "@type": "WebApplication",
        "name": "JamSejuk",
        "url": "https://jamsejuk.id",
        "applicationCategory": "WeatherApplication",
        "operatingSystem": "Web"
      },
      "about": {
        "@type": "City",
        "name": "Bandung",
        "containedInPlace": {
          "@type": "AdministrativeArea",
          "name": "Jawa Barat, Indonesia"
        }
      },
      "dateModified": "2026-12-16T08:04:00Z"
    },
    {
      "@type": "BreadcrumbList",
      "itemListElement": [
        {
          "@type": "ListItem",
          "position": 1,
          "name": "Beranda JamSejuk",
          "item": "https://jamsejuk.id/"
        },
        {
          "@type": "ListItem",
          "position": 2,
          "name": "Bandung",
          "item": "https://jamsejuk.id/kota/bandung"
        }
      ]
    }
  ]
}
```

---

## 3. Spesifikasi Kartu Bagikan (`1200x630 px`) & Templat Pesan Berbagi

### 3.1 Kontrak Teknis Kartu OG (`/api/og`)
Selaras dengan `ADR-002` di `ARCHITECTURE.md` dan `API_CONTRACT.md`:
* **Endpoint Next.js Edge:** `/api/og?city={city_slug}&activity={activity}&slot={YYYYMMDDHH}`
* **Dimensi & Format:** `1200 x 630 px`, `Content-Type: image/png`.
* **Parameter Anti-Basi (`?slot=YYYYMMDDHH`):** Memaksa CDN dan cache pratinjau WhatsApp menarik gambar versi jam terbaru saat tautan dibagikan ulang.
* **Header Cache:** `Cache-Control: public, max-age=900, s-maxage=900, stale-while-revalidate=2700`.
* **Sumber Data:** Membaca ringan `GET /api/v1/cities/{city_slug}/share-meta?activity=...` (dilarang memanggil OpenAQ/Open-Meteo langsung).
* **Zona Aman Visual (*Safe Area*):** Sisakan margin minimal `64 px` di setiap sisi dan jaga fokus konten utama pada area tengah `1072 x 502 px` agar teks penting tidak terpotong oleh pratinjau kotak kecil di WhatsApp maupun feed persegi panjang di X/Facebook.

### 3.2 Tata Letak Kartu 1200x630 untuk Tiga Kondisi Keputusan

#### Kondisi (a): `ideal` (`Skor >= 75`) & Kondisi (b): `compromise` (`Skor 50 - 74`)
Perbedaan visual antara `ideal` dan `compromise` terletak pada **warna aksen kartu skor** (hijau `#15803D` / `#DCFCE7` untuk `ideal`, amber hangat `#B45309` / `#FEF3C7` untuk `compromise`) dan **label statusnya** (*"Jam Paling Nyaman"* vs *"Opsi Cukup Nyaman"*).

```text
+------------------------------------------------------------------------------+
|  [JamSejuk]  Asisten Jam Keluar Rumah              [Mode: Olahraga / Lari]   |
|------------------------------------------------------------------------------|
|                                                                              |
|  BANDUNG • HARI INI                                     +-----------------+  |
|  (atau "REKOMENDASI BESOK" jika >= 21:00 lokal)         |   SKOR NYAMAN   |  |
|                                                         |       86        |  |
|  JAM PALING NYAMAN                                      |     / 100       |  |
|  16:00 - 18:00 WIB                                      |  [ Ideal ]      |  |
|                                                         +-----------------+  |
|  "Suhu mulai teduh & polusi sore menurun."                                   |
|                                                                              |
|------------------------------------------------------------------------------|
|  Hindari: 11:00 - 14:00 WIB   |   Sumber: Sensor Fisik Darat   | jamsejuk.id |
+------------------------------------------------------------------------------+
```
*(Catatan kondisi `compromise`: kotak kanan menggunakan latar `#FEF3C7`, teks `#B45309`, label `[ Cukup Nyaman ]`, dan tajuk kiri `"OPSI PALING LUMAYAN"`).*

#### Kondisi (c): `no_ideal_window` (Hari Buruk Seharian)
Sesuai `EC-01` di `PRD.md`, kartu OG **dilarang keras** menulis *"Jam Terbaik"* atau menonjolkan skor hijau. Warna kotak kanan menggunakan netral terstruktur (`#E2E8F0` / `#334155`) dan blok peringatan memakai merah tenang (`#FEE2E2` / `#B91C1C`).

```text
+------------------------------------------------------------------------------+
|  [JamSejuk]  Asisten Jam Keluar Rumah              [Mode: Olahraga / Lari]   |
|------------------------------------------------------------------------------|
|                                                                              |
|  SURABAYA • HARI INI                                    +-----------------+  |
|                                                         |  MINIM RISIKO   |  |
|  [!] TIDAK ADA JENDELA IDEAL HARI INI                   |       41        |  |
|  Sebaiknya pilih aktivitas di dalam ruang dulu.         |     / 100       |  |
|                                                         | [ Kurang Ideal ]|  |
|  Jika terpaksa keluar, jam paling minim risiko:         +-----------------+  |
|  05:00 - 07:00 WIB                                                           |
|                                                                              |
|------------------------------------------------------------------------------|
|  Alasan: Peluang hujan & udara kurang mendukung | Estimasi Model | jamsejuk.id|
+------------------------------------------------------------------------------+
```

#### Kondisi Pengaman: Bila Data Gagal Dimuat atau `stale_critical`
Jika saat merender `/api/og` backend API tidak terjangkau atau data kosong, Edge renderer tidak boleh mengembalikan HTTP `500`. Tampilkan kartu statis cadangan yang tenang berisi logo **JamSejuk**, nama kota dari parameter URL, slogan *"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*, dan ajakan *"Ketuk tautan untuk cek jadwal terbaru"*.

### 3.3 Templat Pesan Berbagi WhatsApp & Media Sosial

#### Mekanisme Berbagi di Antarmuka
1. **Utama (Ponsel):** Gunakan `navigator.share({ title, text, url })` (Web Share API) dengan menyertakan tautan berparameter `?activity={activity}&slot={slot_version}` agar pratinjau kartu OG di WhatsApp selalu memuat versi mode aktivitas serta jam terbaru.
2. **Cadangan (Desktop / Browser tanpa Web Share API):** Buka `https://wa.me/?text={encodeURIComponent(whatsapp_text)}` pada tab baru, disertai opsi salin teks (*Copy*) satu klik untuk dibagikan ke Instagram Story, X, atau Telegram.

#### Templat Teks per Kondisi Keputusan *(Contoh Ilustrasi)*

**(a) Kondisi `ideal` (`comfort_score >= 75`):**
```text
JamSejuk Bandung Hari Ini (Mode: Olahraga/Lari)
- Jam paling nyaman: 16.00 - 18.00 WIB (Skor 86/100)
- Alasan: Suhu mulai teduh & polusi sore menurun.
- Sebaiknya hindari: 11.00 - 14.00 WIB
Cek jadwal kotamu (tanpa login): https://jamsejuk.id/kota/bandung?activity=olahraga_lari&slot=2026121615
```

**(b) Kondisi `compromise` (`50 <= comfort_score <= 74`):**
```text
JamSejuk Jakarta Hari Ini (Mode: Komuter Motor)
- Opsi paling lumayan: 06.00 - 08.00 WIB (Skor 64/100)
- Catatan: Kondisi cukup nyaman, tetap siapkan perlengkapan sesuai cuaca.
- Sebaiknya hindari: 13.00 - 15.00 WIB
Cek pembaruan tiap jam (tanpa login): https://jamsejuk.id/kota/jakarta?activity=komuter_motor&slot=2026121605
```

**(c) Kondisi `no_ideal_window` (Hari Buruk Seharian):**
```text
JamSejuk Surabaya Hari Ini (Mode: Olahraga/Lari)
- Info kondisi: Belum ada jam yang ideal di luar ruang hari ini, lebih nyaman beraktivitas di dalam ruang.
- Jika terpaksa keluar, jam paling minim risiko: 05.00 - 07.00 WIB (Skor 41/100)
- Pantau jadwal besok atau kondisi terbaru: https://jamsejuk.id/kota/surabaya?activity=olahraga_lari&slot=2026121605
```

*(Aturan Horison Malam `>= 21:00` lokal: Kata `"Hari Ini"` pada baris pertama templat WhatsApp otomatis berganti menjadi `"Besok"` agar penerima pesan di grup komunitas tidak salah jadwal.)*

---

## 4. Daftar Periksa Kesiapan Fase 2 (Untuk Backend, Frontend, & UX Copy)
- [ ] `backend/`: `GET /api/v1/cities/{city_slug}/share-meta` menyuplai `seo.title`, `seo.description`, dan `share_card.whatsapp_text` sesuai ketiga cabang `decision_status` (`ideal`, `compromise`, `no_ideal_window`) serta `horizon_mode` (`hari_ini` vs `besok`).
- [ ] `frontend/`: Halaman `/kota/[slug]` menerapkan metadata OG `1200x630`, canonical tetap `/kota/{city_slug}`, JSON-LD tanpa skema bisnis lokal, serta `sitemap.xml` dan `robots.txt`.
- [ ] `frontend/`: Rute Edge `/api/og` merender PNG `1200x630` dengan warna kontras sesuai status dan memiliki kartu fallback aman tanpa HTTP `500`.
- [ ] `docs/ux-copy/`: `MICROCOPY_AND_CONTENT_GUIDE.md` menyelaraskan nada suara ramah, tenang, dan non-alarmis dari dokumen ini ke seluruh label UI.
