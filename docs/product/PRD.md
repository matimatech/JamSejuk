# Product Requirements Document (PRD) V1: JamSejuk (`PRD.md`)

- **Nama Produk:** JamSejuk
- **Slogan / Visi Produk:** *"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*
- **Versi Dokumen:** `1.0.0` (Fase 1 - *Docs-First Gate*)
- **Status Dokumen:** Terkunci untuk Eksekusi MVP V1
- **Pemilik Dokumen:** Product Manager (PM)
- **Acuan Teknis Terkait:** `docs/architecture/ARCHITECTURE.md`, `docs/architecture/API_CONTRACT.md`

---

## 1. Informasi Dokumen, Visi Produk, Latar Belakang Masalah, & Tujuan

### 1.1 Visi Produk
**JamSejuk** adalah asisten penentu jendela waktu aktivitas luar ruang berbasis web tanpa login untuk warga kota di Indonesia. Alih-alih menyodorkan belasan grafik cuaca dan indeks polusi mentah yang memaksa pengguna menebak sendiri, JamSejuk menggabungkan data cuaca serta kualitas udara per jam menjadi **keputusan jadwal keluar rumah yang langsung terbaca dalam kurang dari 10 detik**.

### 1.2 Latar Belakang Masalah (*Problem Statement*)
Warga perkotaan di Indonesia menghadapi jebakan informasi saat merencanakan aktivitas luar ruang harian:
1. **Ilusi Suhu Pagi & Sore:** Suhu udara di aplikasi cuaca umum sering tampak bersahabat (misalnya `26°C` pada pukul 06.00 pagi), padahal kelembapan tropis membuat suhu terasa (*apparent temperature*) menembus `32°C` disertai konsentrasi debu halus (`PM2.5`) yang sedang mengendap rendah.
2. **Data Terpecah di Banyak Aplikasi:** Pengguna harus membuka aplikasi prakiraan hujan/cuaca dan aplikasi pemantau kualitas udara secara terpisah, lalu mengira-ngira sendiri jam kompromi terbaik sesuai kebutuhan aktivitasnya.
3. **Ketimpangan Sensor Kualitas Udara Lokal:** Stasiun sensor fisik darat di kota-kota Indonesia jumlahnya terbatas dan sewaktu-waktu tidak aktif atau mengirim angka membeku, sehingga aplikasi yang hanya mengandalkan satu sumber sering menampilkan layar kosong atau angka menyesatkan.

### 1.3 Tujuan Produk & Tujuan Pembelajaran (*Product & Learning Goals*)
Proyek JamSejuk dirancang dengan dua sasaran yang saling menguatkan:
- **Sasaran Produk Nyata:** Menghadirkan aplikasi web responsif (*mobile-first*) yang benar-benar membantu pelari, pesepeda, pemotor komuter, dan keluarga memilih jam keluar rumah paling aman serta nyaman setiap hari tanpa hambatan pendaftaran akun.
- **Sasaran Pembelajaran Data *End-to-End*:** Menjadi wahana praktik rekayasa data dari hulu ke hilir yang utuh, mencakup penarikan API publik terjadwal (`dlt` + `OpenAQ v3` + `Open-Meteo`), penyimpanan danau data (`Parquet`), pemodelan gudang data `Star Schema` beserta uji mutu dan *hybrid fallback* (`DuckDB` + `dbt Core`), pemisahan database saji (`PostgreSQL` + `FastAPI`), hingga siklus balik telemetri pengguna nyata (*closed-loop feedback*).

---

## 2. Persona Pengguna Utama & Alur Perjalanan Pengguna (*User Journey*)

### 2.1 Tiga Persona Pengguna V1

| Persona | Mode Aktivitas Baku (`activity`) | Konteks & Kebutuhan Utama | Faktor Cuaca/Udara Paling Kritis |
| :--- | :--- | :--- | :--- |
| **1. Pelari & Pesepeda Rekreasional** | `olahraga_lari` *(Bawaan)* | Mencari jendela 1 sampai 2 jam di pagi atau sore hari untuk latihan fisik dengan tarikan napas intens; sering membagikan jadwal lari bareng ke grup WhatsApp komunitas. | Sangat sensitif pada polusi partikel halus (`PM2.5` / `US AQI`) dan panas lembap (`apparent_temperature`). |
| **2. Pekerja Komuter Bermotor** | `komuter_motor` | Memiliki kelonggaran menggeser jam berangkat atau pulang sekitar 30 sampai 60 menit demi menghindari basah kuyup, angin kencang, dan kepulan polusi jalan raya. | Sangat sensitif pada peluang hujan (`rain_prob_pct`), curah hujan, dan kecepatan angin (`wind_kmh`). |
| **3. Orang Tua & Keluarga Muda** | `santai_keluarga` | Ingin mengajak anak kecil jalan santai atau bermain di taman kota pada jam yang teduh, udaranya layak hirup, dan terik mataharinya ramah kulit anak. | Membutuhkan keseimbangan merata antara kebersihan udara, keteduhan suhu, bebas hujan, dan indeks sinar `UV` rendah. |

### 2.2 Alur Keputusan Pengguna `< 10 Detik` (*Core User Journey*)

```mermaid
flowchart TD
    A["1. Buka JamSejuk (Utama atau /kota/{city_slug})"] --> B{"Ada Pilihan di Browser / URL?"}
    B -->|"Slug URL / Memori Ada"| C["Muat Kota & Mode Aktivitas Terkait"]
    B -->|"Pengunjung Baru"| D["Muat Bawaan: jakarta + olahraga_lari"]
    C --> E{"Jam Lokal Kota >= 21:00?"}
    D --> E
    E -->|"Tidak (< 21:00)"| F["Horison: hari_ini"]
    E -->|"Ya (>= 21:00)"| G["Horison: besok (Rekomendasi Besok)"]
    F --> H{"Status Keputusan (decision_status)"}
    G --> H
    H -->|"ideal / compromise"| I["Tampilkan 2 Jendela Terbaik + Jam Dihindari + Lencana Sumber Data"]
    H -->|"no_ideal_window"| J["Tampilkan Peringatan Dalam Ruang + 1 Jam Paling Minim Risiko"]
    I --> K["Aksi Lanjutan 1-Klik: Bagikan Kartu WA atau Nilai Nyaman/Kurang Pas"]
    J --> K
```

1. **Detik 0 - 3 (Masuk Tanpa Hambatan):** Pengguna membuka alamat utama atau tautan `/kota/{city_slug}` dari ponsel. Halaman langsung memuat rekomendasi tanpa layar *login*, *pop-up* pendaftaran, ataupun paksaan izin lokasi GPS perangkat.
2. **Detik 3 - 7 (Tangkap Keputusan Utama):** Mata pengguna langsung tertuju pada Kartu Keputusan Utama di paruh atas layar (*above the fold*) yang memuat Jendela Jam Terbaik #1 dan #2, skor kenyamanan (`0-100`), kalimat alasan singkat berbahasa sehari-hari, serta blok jam yang sebaiknya dihindari.
3. **Detik 7 - 10 (Sesuaikan Konteks atau Ambil Tindakan):** Bila perlu, pengguna mengganti kota atau mengetuk pil mode aktivitas (`olahraga_lari`, `komuter_motor`, `santai_keluarga`) dengan perubahan instan; pengguna kemudian menetapkan jadwal keluarnya, membagikan kartu jadwal ke WhatsApp, atau menekan tombol *feedback* 1-klik.

---

## 3. Cakupan Produk V1 (*Product Scope*)

### 3.1 Daftar 9 Kota Awal Indonesia Lintas 3 Zona Waktu
Cakupan lokasi V1 dikunci pada **9 kota besar** yang mewakili tiga zona waktu resmi Indonesia (`WIB`, `WITA`, `WIT`) untuk menguji ketepatan waktu lokal kota sejak hari pertama:

| No | Nama Kota | Provinsi | Kode Baku (`city_slug`) | Zona Waktu IANA (`timezone`) | Label (`tz_label`) | Catatan Peran V1 |
| :---: | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | **Jakarta** | DKI Jakarta | `jakarta` | `Asia/Jakarta` | `WIB` | Kota bawaan (*default*) pengunjung baru |
| 2 | **Bandung** | Jawa Barat | `bandung` | `Asia/Jakarta` | `WIB` | Basis komunitas lari & sepeda tinggi |
| 3 | **Surabaya** | Jawa Timur | `surabaya` | `Asia/Jakarta` | `WIB` | Karakteristik kota pesisir bersuhu terik |
| 4 | **Yogyakarta** | DI Yogyakarta | `yogyakarta` | `Asia/Jakarta` | `WIB` | Komunitas komuter harian & wisata keluarga |
| 5 | **Semarang** | Jawa Tengah | `semarang` | `Asia/Jakarta` | `WIB` | Kota pesisir utara Jawa (kelembapan tinggi) |
| 6 | **Medan** | Sumatera Utara | `medan` | `Asia/Jakarta` | `WIB` | Representasi utama wilayah Sumatera (`WIB`) |
| 7 | **Denpasar** | Bali | `denpasar` | `Asia/Makassar` | `WITA` | Pengujian zona `WITA` & aktivitas luar ruang |
| 8 | **Makassar** | Sulawesi Selatan | `makassar` | `Asia/Makassar` | `WITA` | Representasi utama Indonesia Tengah (`WITA`) |
| 9 | **Jayapura** | Papua | `jayapura` | `Asia/Jayapura` | `WIT` | Pengujian selisih `+2 jam` dari `WIB` (`WIT`) |

### 3.2 Tiga Mode Aktivitas Baku
Seluruh lapisan sistem (`dbt`, `PostgreSQL`, `FastAPI`, `Next.js`, dan penyimpanan browser) wajib memakai 3 kode pengenal baku berikut tanpa variasi:
1. `olahraga_lari` (Label tampil: **Olahraga / Lari**, bobot kualitas udara 35%, suhu terasa 30%, hujan 20%, UV 10%, angin 5%; *safety cap* pada hujan `>= 70%` atau `US AQI >= 155`).
2. `komuter_motor` (Label tampil: **Komuter Motor**, bobot hujan 45%, angin 20%, kualitas udara 15%, suhu terasa 15%, UV 5%; *safety cap* pada hujan `>= 70%` atau angin `>= 35 km/jam`).
3. `santai_keluarga` (Label tampil: **Santai / Keluarga**, bobot kualitas udara 30%, suhu terasa 25%, hujan 25%, UV 15%, angin 5%; *safety cap* pada hujan `>= 70%` atau `US AQI >= 155`).

---

## 4. Kebutuhan Fungsional (*Functional Requirements*) & Batasan Non-Goals

### 4.1 Daftar Kebutuhan Fungsional (`FR-01` s.d. `FR-07`) dengan Prioritas MoSCoW

| Kode | Prioritas MoSCoW | Nama Fitur & Spesifikasi Perilaku | User Story Terkait | Kontrak API / Penyimpanan |
| :--- | :---: | :--- | :--- | :--- |
| **`FR-01`** | **Must-Have** | **Pemilih Kota & Mode Aktivitas Tanpa Login:** Pengguna dapat berpindah di antara 9 kota V1 dan 3 mode aktivitas dalam 1 ketukan. Pilihan terakhir disimpan otomatis di browser tanpa akun; jika pengguna masuk lewat URL `/kota/{city_slug}`, kota pada URL diutamakan untuk tampilan tersebut. | *Sebagai pengunjung harian, saya ingin aplikasi mengingat kota dan aktivitas pilihan saya tanpa daftar akun, supaya kunjungan berikutnya langsung menampilkan jadwal saya.* | `GET /api/v1/cities`; `localStorage` (`jamsejuk_pref_v1`); *cookie* (`jamsejuk_city`, `jamsejuk_mode`). |
| **`FR-02`** | **Must-Have** | **Kartu Keputusan Jendela Jam Terbaik & Jam Dihindari:** Menampilkan hingga 2 jendela waktu terbaik berdurasi 2 jam pada jam aktif (`05:00 - 21:00` waktu lokal kota) lengkap dengan `comfort_score` (`0-100`), `decision_status` (`ideal`, `compromise`, `no_ideal_window`), kalimat alasan berbasis aturan (`reason_text`), metrik ringkas, serta rentang `avoid_windows`. | *Sebagai pelari atau komuter, saya ingin langsung melihat 2 opsi jam paling nyaman beserta jam yang harus dihindari dan alasannya, supaya saya bisa mengambil keputusan jadwal dalam hitungan detik.* | `GET /api/v1/cities/{city_slug}/recommendations?activity=...` |
| **`FR-03`** | **Must-Have** | **Lencana Kejujuran Sumber Data & Indikator Kesegaran:** Setiap kartu rekomendasi wajib mencantumkan asal data kualitas udara (`sensor_fisik` dari OpenAQ v3 vs `estimasi_model` dari Open-Meteo saat `fallback_active = true`), jam pembaruan lokal (`updated_time_short`), serta pita status kesegaran (`fresh`, `stale_warning`, `stale_critical`). | *Sebagai warga kota yang kritis, saya ingin tahu apakah angka udara berasal dari alat sensor fisik terdekat atau estimasi model cuaca dan kapan terakhir diperbarui, supaya saya percaya pada rekomendasinya.* | Objek `data_source` & `freshness` pada `/recommendations`. |
| **`FR-04`** | **Must-Have** | **Pergeseran Horison Otomatis Hari Ini vs Besok:** Ketika waktu lokal di kota tujuan menunjukkan `< 21:00`, aplikasi menyajikan jadwal `hari_ini`; ketika memasuki `>= 21:00` waktu lokal kota, aplikasi otomatis menyajikan jadwal `besok` dengan penanda visual tegas **"Rekomendasi Besok"**. | *Sebagai pelari pagi yang mengecek jadwal pada pukul 21.30 malam sebelum tidur, saya ingin langsung melihat rekomendasi besok pagi, bukan sisa jam tengah malam hari ini.* | Objek `horizon` (`mode`: `hari_ini` \| `besok`) pada `/recommendations`. |
| **`FR-05`** | **Should-Have** | **Halaman Publik Kota (Programmatic SEO) & Kartu Bagikan WhatsApp:** Setiap kota memiliki halaman publik `/kota/{city_slug}` yang terindeks mesin pencari, gambar pratinjau kartu `1200x630 px` dinamis, serta tombol bagikan ke WhatsApp (Web Share API dengan cadangan tautan `wa.me` berisi teks jadwal rapi). | *Sebagai anggota komunitas olahraga atau keluarga, saya ingin membagikan kartu jadwal nyaman kotaku ke grup WhatsApp sekali ketuk, supaya teman-teman langsung melihat ringkasannya tanpa membuka tabel.* | `GET /api/v1/cities/{city_slug}/share-meta`; rute Next.js `/kota/[slug]` & `/api/og?slot=YYYYMMDDHH`. |
| **`FR-06`** | **Should-Have** | **Umpan Balik Kenyamanan 1-Klik Anonim (*Closed-Loop*):** Menyediakan pertanyaan *"Apakah jam ini terasa nyaman?"* dengan tombol **Nyaman** / **Kurang Pas**. Klik pengguna memperbarui tampilan secara instan, mengunci tombol untuk slot jam tersebut di browser, dan merekam pilihan secara *idempotent* ke database. | *Sebagai pengguna di lapangan, saya ingin memberi penilaian cepat dalam 1 ketukan apakah cuaca nyata sesuai skor aplikasi, tanpa dipaksa mengisi formulir atau login.* | `POST /api/v1/feedback`; `localStorage` (`jamsejuk_fb_locks_v1`); tabel `app_user_feedback`. |
| **`FR-07`** | **Could-Have** | **Pita Skor Per Jam (`hourly_strip`) & Penjelas Istilah Awam (*Tooltips*):** Menyajikan deretan skor jam aktif berdampingan di bawah kartu utama beserta keterangan singkat 1 kalimat bahasa sehari-hari (tanpa nada menakut-nakuti) saat pengguna menyentuh istilah `PM2.5`, `US AQI`, `Suhu Terasa`, atau label sumber data. | *Sebagai pekerja dengan jam istirahat terbatas atau orang awam data, saya ingin melihat perbandingan jam terdekat dan arti istilah teknis secara sederhana.* | Array `hourly_strip` pada `/recommendations` & kamus *microcopy* UI. |

### 4.2 Daftar Eksplisit Di Luar Cakupan V1 (*Out-of-Scope / Non-Goals*)
Untuk melindungi fokus belajar *end-to-end* dan mencegah pembengkakan ruang lingkup (*scope creep*), fitur berikut **dilarang dibangun pada rilis V1**:
1. **Sistem Akun, Login, atau Profil Pengguna:** Tidak ada autentikasi email, kata sandi, maupun *login* sosial (Google/GitHub).
2. **Peta Polusi Interaktif (*GIS Heatmap*) & Dashboard Grafik Historis:** Tidak membangun peta warna sebaran polusi atau grafik tren historis mingguan/bulanan yang menggeser produk kembali menjadi dashboard pasif.
3. **Titik Koordinat GPS Bebas di Luar 9 Kota V1:** Tidak meminta akses lokasi GPS perangkat dan tidak melayani pencarian kecamatan/desa bebas di V1.
4. **Aplikasi *Mobile Native* & Notifikasi *Push* Latar Belakang:** V1 murni hadir sebagai aplikasi web responsif; fitur pengingat pagi otomatis ditunda ke V1.5.
5. **Kalimat Alasan Berbasis LLM / *Chatbot* AI:** Penjelasan `reason_text` wajib dihasilkan secara deterministik lewat aturan SQL di `dbt`, bukan panggilan API LLM berbayar yang berisiko lambat atau berhalusinasi.

---

## 5. Kebutuhan Non-Fungsional (*Non-Functional Requirements* `NFR-01` s.d. `NFR-05`)

- **`NFR-01` (Kecepatan Muat & Responsivitas Mobile-First):** Waktu muat tampilan bermakna pertama halaman web pada jaringan seluler 4G wajib **`< 3 detik`** sehingga total waktu pengguna memahami keputusan tetap **`< 10 detik`**. Pembacaan API dari cache memori `FastAPI` ditargetkan `< 50 ms` dan pembuatan gambar kartu OG di Next.js Edge `< 200 ms`, dengan tata letak utama dirancang untuk lebar layar ponsel `360px - 390px`.
- **`NFR-02` (Privasi Penuh Tanpa Data Pribadi / *Zero-PII*):** Aplikasi tidak mengumpulkan nama, alamat email, nomor telepon, maupun koordinat lokasi pribadi pengguna. Pengenal `anon_client_id` hanya berupa UUID v4 acak di browser pengguna semata-mata untuk mencegah duplikasi penilaian *feedback* pada jam yang sama.
- **`NFR-03` (Kebenaran Zona Waktu Lokal Kota Tujuan):** Seluruh jam yang ditampilkan di layar, metadata SEO, dan kartu WhatsApp **wajib selalu mencerminkan zona waktu resmi kota yang sedang dipilih** (`WIB` untuk `Asia/Jakarta`, `WITA` untuk `Asia/Makassar`, `WIT` untuk `Asia/Jayapura`). Antarmuka klien dilarang mengonversi jam kota tujuan ke zona waktu perangkat pengunjung.
- **`NFR-04` (Kejujuran Sumber Data & Gerbang Mutu):** Label `sensor_fisik` hanya boleh ditampilkan apabila data `OpenAQ v3` lolos keempat gerbang uji mutu pipa analitik sekaligus (usia bacaan `<= 3 jam`, nilai `0.5 <= pm25 <= 900 µg/m³`, simpangan baku 6 jam `STDDEV > 0` alias tidak membeku, dan jarak stasiun `<= 25 km`). Bila gagal salah satu, sistem wajib jujur melabelinya sebagai `estimasi_model`.
- **`NFR-05` (Ketahanan & Penghematan Sumber Daya *Free Tier*):** Jejak database saji `PostgreSQL` (`jamsejuk_serving`) wajib dijaga **`< 50 MB`** dengan hanya menyimpan jendela aktif 48 jam dan tabel *feedback*. Beban baca ke database ditekan `> 95%` melalui caching 3 lapis (CDN/ISR 15 menit + `TTLCache` RAM FastAPI yang dihangatkan via `/api/v1/internal/cache/warm` + indeks komposit PostgreSQL), dan backend API tidak pernah memanggil API eksternal secara langsung saat melayani pengunjung.

---

## 6. Matriks Penanganan Kondisi Khusus (*Edge Cases* Produk)

Setiap komponen dari pipa `dbt`, endpoint `FastAPI`, hingga antarmuka `Next.js` wajib menangani 6 kondisi lapangan berikut secara seragam:

| Kode | Skenario Kondisi Khusus | Pemicu Teknis Baku | Perilaku Wajib pada Antarmuka & Data Produk |
| :--- | :--- | :--- | :--- |
| **`EC-01`** | **Hari Buruk Seharian** *(Hujan lebat merata atau polusi tinggi sepanjang hari)* | Seluruh jendela 2 jam pada jam aktif (`05:00 - 21:00` lokal) memiliki skor `< 50` atau terkena *safety cap* -> `decision_status = "no_ideal_window"`. | **Dilarang** menampilkan klaim *"Jam Terbaik"* (`best_windows` dikosongkan `[]`). Ubah tajuk kartu utama menjadi peringatan jujur (**"Tidak Ada Jendela Ideal di Luar Hari Ini"** + saran aktivitas dalam ruang), serta tampilkan 1 objek `least_risk_window` bertajuk **"Jam Paling Minim Risiko (Jika Terpaksa Keluar)"**. |
| **`EC-02`** | **Sensor Fisik `OpenAQ` Mati, Kosong, atau Membeku** | Salah satu dari 4 gerbang uji mutu gagal di model `dbt` Silver/Gold. | Pipa otomatis beralih (*fallback*) ke estimasi polusi `Open-Meteo` (`data_source.type = "estimasi_model"`, `fallback_active = true`). Halaman tetap memuat rekomendasi penuh tanpa layar *error*, disertai lencana transparan bahwa data menggunakan estimasi model area. |
| **`EC-03`** | **Data Pipa Terlambat Diperbarui (*Stale Data*)** | Selisih waktu baca terhadap `pipeline_updated_at_utc` (`age_minutes`). | **1) Terlambat ringan (`120 - 360 menit` / 2-6 jam -> `stale_warning`):** Tetap tampilkan rekomendasi dari prakiraan 48 jam terakhir di DB dengan pita kuning peringatan usia data.<br>**2) Terlambat kritis (`> 360 menit` / > 6 jam -> `stale_critical`):** Sembunyikan klaim angka skor presisi agar tidak menyesatkan pengguna, tampilkan status tenang bahwa pembaruan data sedang tertunda beserta tombol muat ulang. |
| **`EC-04`** | **Akses Malam Hari** *(Pengguna mengecek jadwal untuk besok pagi)* | Jam lokal di kota tujuan menunjukkan pukul **`>= 21:00`** (`horizon.mode = "besok"`). | Backend otomatis menyajikan keputusan untuk tanggal lokal esok hari (`target_date_local` H+1). Antarmuka memasang penanda jelas **"Rekomendasi Besok"** di atas kartu utama agar pengguna tidak salah mengira jadwal tersebut milik malam yang sedang berjalan. |
| **`EC-05`** | **Perbedaan Zona Waktu Perangkat vs Kota Tujuan** | Pengunjung di zona `WIB` membuka kota `WITA` (`denpasar`, `makassar`) atau `WIT` (`jayapura`), atau sebaliknya. | Seluruh string waktu (`16:00 - 18:00 WIT`, `updated_time_short`) wajib dirender langsung dari teks waktu lokal kota tujuan yang dikirim API tanpa konversi objek `Date` browser lokal. |
| **`EC-06`** | **Klik Ganda / Spam pada Tombol *Feedback* 1-Klik** | Pengguna menekan tombol *feedback* berkali-kali pada slot jam yang sama atau mengirim permintaan beruntun. | Di browser, kunci tombol seketika setelah 1 klik menggunakan `localStorage` (`jamsejuk_fb_locks_v1` dengan kunci komposit `city_slug:activity:hour_slot_utc`, bersihkan kunci berusia `> 48 jam`). Di server, terapkan batasan `10 permintaan/menit/IP` (`429`) dan kunci `UNIQUE` database yang membalas duplikat dengan tenang (`200 OK`, `duplicate_ignored: true`). |

---

## 7. Metrik Keberhasilan, Peta Jalan Iterasi, & Kriteria Lulus Uji Rilis

### 7.1 Metrik Keberhasilan Produk (*North Star & Guardrail Metrics*)

| Kelompok Metrik | Nama Metrik | Definisi Pengukuran | Target Acuan MVP V1 |
| :--- | :--- | :--- | :--- |
| **North Star Metric** | **Sesi Keputusan Mingguan Berulang (*Weekly Returning Decision Sessions*)** | Jumlah perangkat/pengunjung unik yang membuka rekomendasi JamSejuk minimal **3 hari berbeda dalam 7 hari terakhir**. | Menunjukkan pola pakai berulang di kalangan penguji awal komunitas (bukan sekadar klik penasaran satu kali). |
| **Metrik Produk & Distribusi** | **Laju Berbagi & Partisipasi *Feedback*** | Persentase sesi kunjungan yang menekan tombol **Bagikan ke WhatsApp** atau mengirim 1 klik penilaian kenyamanan (`app_user_feedback`). | Minimal `>= 5%` sesi memberi sinyal interaksi nyata (*share* atau *feedback*) untuk bahan kalibrasi skor. |
| **Guardrail Pengalaman** | **Waktu Sampai Keputusan (*Time-to-Decision*)** | Waktu dari halaman mulai dibuka hingga Kartu Keputusan Utama selesai tampil utuh di layar ponsel. | Muat halaman `< 3 detik`; pemahaman keputusan `< 10 detik` tanpa langkah login. |
| **Guardrail Keandalan Data** | **Kepatuhan Kesegaran Pipa (*Freshness SLA*)** | Persentase jam operasional di mana seluruh 9 kota berada pada status `fresh` (`age_minutes < 120`). | `>= 95%` siklus jam berada pada status `fresh`, dan `0%` kegagalan tampilan ketika sensor fisik `OpenAQ` padam. |

### 7.2 Peta Jalan Produk Bertahap (`V1 -> V1.5 -> V2`)

- **Fase V1 (MVP Mesin Keputusan Utuh - Fokus Saat Ini):**
  Pipa per jam (`OpenAQ v3` + `Open-Meteo` -> `Parquet` -> `DuckDB` + `dbt` -> `PostgreSQL`), REST API `FastAPI` ber-cache RAM, web responsif `Next.js` tanpa login untuk 9 kota (`WIB`/`WITA`/`WIT`) dan 3 mode aktivitas, halaman SEO `/kota/[slug]`, kartu gambar WhatsApp `next/og`, serta *feedback* 1-klik anonim.
- **Fase V1.5 (Pengikat Kebiasaan & Perluasan Kota):**
  Langganan pengingat jadwal pagi otomatis ringan lewat bot Telegram atau email tanpa sistem kata sandi rumit (*"Pagi ini Bandung skor 85 untuk lari pukul 06.00 - 08.00 WIB"*), serta penambahan cakupan kota berdasarkan ketersediaan stasiun sensor baru.
- **Fase V2 (Kalibrasi Skor Berbasis Data Pihak Pertama):**
  Pipa penarikan balik tabel `app_user_feedback` ke danau data `Bronze`/`Silver` untuk membandingkan skor rumus awal terhadap persepsi kenyamanan warga nyata di tiap kota, mengkalibrasi bobot *Comfort Window Score* per iklim daerah, serta menyajikan ringkasan pola jam terbersih bulanan tiap kota.

### 7.3 Daftar Periksa Kriteria Lulus Uji Rilis (*Acceptance Criteria* `AC-01` s.d. `AC-06`)

Rilis JamSejuk V1 hanya boleh dinyatakan lulus gerbang kualitas apabila keenam kriteria uji berikut terpenuhi seluruhnya:

- [ ] **`AC-01` (Muat Cepat Tanpa Login & Persistensi Preferensi):** Ketika halaman utama dibuka di sesi browser bersih tanpa *cookie*, rekomendasi `jakarta` dengan mode `olahraga_lari` tampil utuh dalam `< 3 detik` tanpa permintaan login; saat kota diganti ke `makassar` dan mode ke `komuter_motor` lalu halaman dimuat ulang, pilihan `makassar` + `komuter_motor` langsung aktif dari `jamsejuk_pref_v1` / *cookie*.
- [ ] **`AC-02` (Ketepatan Diferensiasi 3 Mode Aktivitas):** Pada kota dan jam data yang sama, pemanggilan `/api/v1/cities/{city_slug}/recommendations` untuk `olahraga_lari`, `komuter_motor`, dan `santai_keluarga` terbukti mengembalikan skor, aturan *safety cap*, serta `reason_text` yang berbeda sesuai bobot masing-masing mode.
- [ ] **`AC-03` (Ketahanan *Hybrid Fallback* & Kejujuran Lencana Sumber):** Ketika data sensor fisik `OpenAQ` untuk suatu kota kosong, berusia `> 3 jam`, di luar rentang wajar, atau angkanya membeku, pipa `dbt` terbukti beralih mulus ke `Open-Meteo` tanpa gagal jalan, dan respons API maupun kartu UI menampilkan `data_source.type = "estimasi_model"` (`fallback_active = true`).
- [ ] **`AC-04` (Kepatuhan Penanganan Hari Buruk & Kesegaran Data):** Pada data uji di mana seluruh jendela aktif memiliki skor `< 50` atau terkena *safety cap*, UI terbukti tidak menampilkan kartu *"Jam Terbaik"* (`best_windows = []`) dan beralih menampilkan peringatan aktivitas dalam ruang beserta `least_risk_window`; simulasi usia data `120 - 360 menit` memunculkan pita `stale_warning`, dan usia `> 360 menit` mengaktifkan perlindungan `stale_critical`.
- [ ] **`AC-05` (Akurasi Lintas 3 Zona Waktu & Pergeseran Malam `>= 21:00`):** Pengujian silang pada `jakarta` (`WIB`), `denpasar` (`WITA`), dan `jayapura` (`WIT`) dari perangkat berzona waktu apa pun selalu menampilkan label jam asli kota tujuan tanpa pergeseran konversi browser; simulasi waktu lokal kota `>= 21:00` otomatis mengembalikan `horizon.mode = "besok"` dengan label UI **"Rekomendasi Besok"**.
- [ ] **`AC-06` (Halaman SEO Kota, Kartu OG WhatsApp, & *Idempotency Feedback*):** Rute `/kota/bandung` menghasilkan metadata HTML SEO dan gambar `/api/og` (`1200x630 px`, HTTP `200`, `image/png`) yang sesuai dengan data `/share-meta`; pengiriman klik ganda `POST /api/v1/feedback` dengan `(anon_client_id, city_slug, activity, hour_slot_utc)` identik hanya menulis tepat **1 baris** di `app_user_feedback`, mengembalikan respons tenang tanpa *error* `500`, dan tombol di layar terkunci oleh `jamsejuk_fb_locks_v1`.
