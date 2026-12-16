# Panduan Microcopy & Konten Antarmuka JamSejuk (`MICROCOPY_AND_CONTENT_GUIDE.md`)

- **Produk:** JamSejuk (*"Cari jam paling sejuk dan nyaman sebelum keluar rumah"*)
- **Versi Dokumen:** `1.0.0` (Fase 1 - *Docs-First Gate*)
- **Status Dokumen:** Terkunci sebagai Acuan Teks UI Fase 2 (`frontend/` & `backend/`)
- **Pemilik Dokumen:** Technical Writer & Docs
- **Acuan Terkait:** `docs/product/PRD.md`, `docs/architecture/ARCHITECTURE.md`, `docs/architecture/API_CONTRACT.md`, `docs/growth/BRAND_AND_SEO_SPEC.md`

Dokumen ini menjadi sumber tunggal (*single source of truth*) untuk seluruh teks antarmuka aplikasi web **JamSejuk** agar konsisten, ramah bagi orang awam, dan siap disalin langsung ke komponen `Next.js` maupun respons `FastAPI` pada Fase 2.

---

## 1. Prinsip Bahasa & Aturan Penulisan JamSejuk

Seluruh teks di layar, *tooltip*, pita peringatan, hingga tombol aksi wajib mematuhi lima aturan berikut:

1. **Tenang & Tidak Menakut-nakuti:** Hindari istilah medis atau kata yang memicu panik seperti *"berbahaya mematikan"*, *"beracun"*, *"sesak napas"*, atau *"darurat polusi"*. Saat kondisi buruk, beri saran praktis yang menenangkan seperti *"Sebaiknya pilih aktivitas di dalam ruang dulu."*
2. **Membumi untuk Orang Awam:** Terjemahkan istilah data (`PM2.5`, `US AQI`, *apparent temperature*) menjadi dampak yang langsung terasa di tubuh dan aktivitas harian dalam **1 kalimat sederhana**.
3. **Utamakan Keputusan Sebelum Angka:** Pengguna datang untuk tahu *jam berapa sebaiknya berangkat* atau *jam berapa perlu ditunda*. Tampilkan waktu dan alasan praktis lebih dulu, baru diikuti skor atau angka pendukung.
4. **Jujur Soal Asal & Umur Data:** Jangan menyamarkan keterbatasan data. Jika sensor fisik kota sedang mati/membeku atau pembaruan pipa terlambat, tampilkan lencana dan pita informasi secara terbuka.
5. **Kunci Zona Waktu Kota Tujuan (`WIB` / `WITA` / `WIT`):** Seluruh jam di layar wajib mengikuti zona waktu kota yang dipilih apa adanya dari API (`hour_local_label`, `updated_time_short`), tidak boleh dikonversi ke jam perangkat pengunjung, dan selalu menuliskan label zona waktu (`16:00 - 18:00 WIB`).

### Nada Kata yang Dipakai vs Dihindari

| Konteks | Gunakan (Ramah & Praktis) | Hindari (Kaku / Menakutkan) |
| :--- | :--- | :--- |
| Polusi tinggi | *"Udara sedang kurang bersih, lebih nyaman beraktivitas di dalam ruang."* | *"Awas udara beracun! Risiko gangguan pernapasan akut."* |
| Sensor fisik mati | *"Estimasi Model Area (Open-Meteo)"* | *"ERROR: Sensor OpenAQ gagal merespons."* |
| Hari hujan/buruk seharian | *"Belum ada jam ideal di luar hari ini"* | *"Peringatan Cuaca Ekstrem! Dilarang Keluar Rumah!"* |
| Skor rendah kompromi | *"Cukup Nyaman"* / *"Opsi Paling Lumayan"* | *"Skor Buruk / Tidak Direkomendasikan"* |

---

## 2. Kamus Tooltip Istilah Teknis & Lencana Sumber Data (1 Kalimat Ramah Awam)

Setiap istilah teknis di antarmuka cukup diberi ikon info kecil (`i`) yang memunculkan teks **tepat 1 kalimat** berikut saat disentuh atau diklik:

| Kunci Konten (`copy_key`) | Istilah / Label di UI | Lokasi Muncul | Teks Tooltip Resmi (1 Kalimat Bahasa Sehari-hari) |
| :--- | :--- | :--- | :--- |
| `tooltip_pm25` | **PM2.5** | Detail metrik kartu jam | Butiran debu sangat halus yang melayang di udara; makin rendah angkanya, makin ringan dan nyaman udara untuk dihirup saat beraktivitas. |
| `tooltip_us_aqi` | **US AQI** | Detail angka indeks udara | Skala ringkas 0 sampai 500 untuk membaca kebersihan udara saat ini, di mana angka di bawah 50 terasa segar dan di atas 150 sebaiknya mengurangi olahraga berat di luar. |
| `tooltip_apparent_temp` | **Suhu Terasa** (*Apparent Temperature*) | Detail angka suhu kartu | Suhu yang benar-benar dirasakan kulit setelah memperhitungkan kelembapan udara dan hembusan angin, sehingga lebih pas menggambarkan rasa gerah atau sejuknya. |
| `tooltip_comfort_score` | **Skor Kenyamanan (`0-100`)** | Lencana skor di kartu utama | Nilai gabungan 0 sampai 100 yang menghitung kecocokan udara, suhu terasa, peluang hujan, sinar UV, dan angin khusus untuk aktivitas pilihanmu pada jam tersebut. |
| `tooltip_rain_prob` | **Peluang Hujan** | Detail metrik peluang hujan | Perkiraan persentase kemungkinan turunnya hujan pada rentang jam tersebut di wilayah kota pilihanmu, sehingga kamu bisa memperkirakan perlu tidaknya menunda jadwal atau membawa jas hujan. |
| `tooltip_uv_index` | **Indeks UV** | Detail metrik sinar matahari | Ukuran kekuatan sinar matahari di jam tersebut; angka 0 sampai 2 terasa teduh di kulit, sedangkan angka 6 ke atas menandakan terik yang membuat cepat silau dan gerah. |
| `badge_sensor_fisik` | **Sensor Fisik Darat (OpenAQ)** | Lencana sumber data saat `data_source.type = "sensor_fisik"` | Angka kualitas udara diambil langsung dari alat pengukur fisik di kota tersebut yang masih aktif mengirim pembaruan. |
| `badge_estimasi_model` | **Estimasi Model Area (Open-Meteo)** | Lencana sumber data saat `data_source.type = "estimasi_model"` | Angka kualitas udara dihitung dari perkiraan model cuaca wilayah karena alat ukur fisik terdekat sedang tidak mengirim data. |

> **Catatan Ringkas untuk Pengembang UI:** Jika komponen detail metrik hanya memiliki satu ikon info gabungan untuk **Peluang Hujan & UV**, gunakan kalimat gabungan berikut: *"Perkiraan kemungkinan turun hujan dan tingkat terik sinar matahari pada jam tersebut agar kamu bisa menyiapkan perlindungan atau menggeser waktu keluar."*

---

## 3. Teks Baku Status Produk, Pemilih Konteks, & Edge Cases PRD

Tabel berikut memetakan setiap kondisi pada `PRD.md` (`FR-01` s.d. `FR-07`, `EC-01` s.d. `EC-06`) dan `API_CONTRACT.md` langsung ke teks siap pakai. Variabel dalam kurung kurawal (`{...}`) diisi secara dinamis dari respons JSON API.

### 3.1 Label Pemilih Kota, Mode Aktivitas, & Pengenal Zona Tanpa Login (`FR-01`)

| Elemen UI | Kunci / Nilai Baku API | Teks Baku di Layar |
| :--- | :--- | :--- |
| Slogan header | `-` | `Cari jam paling sejuk dan nyaman sebelum keluar rumah` |
| Label pemilih kota | `city_slug` | `Pilih Kota` |
| Label mode aktivitas | `olahraga_lari` | `Olahraga / Lari` |
| Label mode aktivitas | `komuter_motor` | `Komuter Motor` |
| Label mode aktivitas | `santai_keluarga` | `Santai / Keluarga` |
| Catatan privasi tanpa login | `localStorage` | `Kota dan mode pilihanmu tersimpan otomatis di browser ini tanpa perlu login.` |

### 3.2 Tajuk Horison Waktu (`FR-04` & `EC-04`)

| Kondisi API (`horizon.mode`) | Lencana Horison | Tajuk Bagian Utama | Penjelasan Singkat di Bawah Tajuk |
| :--- | :--- | :--- | :--- |
| `"hari_ini"` (`< 21:00` waktu lokal kota) | `Hari Ini` | `Jadwal Nyaman Hari Ini` | `Menampilkan pilihan waktu terbaik pukul 05:00 - 21:00 {tz_label}.` |
| `"besok"` (`>= 21:00` waktu lokal kota) | `Rekomendasi Besok` | `Rekomendasi Besok ({city_name})` | `Karena di {city_name} sudah malam, jadwal ini disiapkan untuk aktivitas besok pagi hingga sore ({tz_label}).` |

### 3.3 Kartu Keputusan Utama & Hari Buruk Seharian (`FR-02` & `EC-01`)

| Kondisi API (`decision_status`) | Elemen Kartu | Teks Baku Siap Salin |
| :--- | :--- | :--- |
| `"ideal"` (`comfort_score >= 75`) | Lencana status | `Ideal` |
| `"ideal"` | Tajuk Kartu #1 | `Jam Paling Nyaman` |
| `"ideal"` | Tajuk Kartu #2 | `Alternatif Nyaman` |
| `"compromise"` (`50 <= comfort_score <= 74`) | Lencana status | `Cukup Nyaman` |
| `"compromise"` | Tajuk Kartu #1 | `Opsi Paling Lumayan` |
| `"compromise"` | Sub-teks catatan | `Hari ini belum ada jam yang benar-benar ideal, namun sela waktu ini masih cukup nyaman untuk keluar.` |
| `"ideal"` atau `"compromise"` | Tajuk blok hindari (`avoid_windows`) | `Sebaiknya Hindari` |
| `"ideal"` atau `"compromise"` | Teks jika `avoid_windows` kosong | `Tidak ada rentang jam yang perlu dihindari secara khusus pada jam aktif ini.` |
| **`"no_ideal_window"` (`EC-01`)** | **Tajuk Kartu Peringatan Utama** | **`Tidak Ada Jendela Ideal di Luar Hari Ini`** *(ganti `"Hari Ini"` menjadi `"Besok"` saat `horizon.mode = "besok"`)* |
| **`"no_ideal_window"` (`EC-01`)** | **Isi Saran Aktivitas Dalam Ruang** | `Cuaca atau kualitas udara di {city_name} kurang bersahabat seharian. Sebaiknya pilih aktivitas di dalam ruang dulu.` |
| **`"no_ideal_window"` (`EC-01`)** | **Tajuk Subkartu `least_risk_window`** | **`Jam Paling Minim Risiko (Jika Terpaksa Keluar)`** |
| **`"no_ideal_window"` (`EC-01`)** | **Keterangan Subkartu** | `Sela waktu paling ringan hari ini jika tetap perlu berangkat atau beraktivitas di luar.` |

### 3.4 Status Sumber Data & Kesegaran Pipa (`FR-03`, `EC-02`, & `EC-03`)

| Kondisi API | Lokasi Tampil | Teks Baku Siap Salin |
| :--- | :--- | :--- |
| `data_source.type = "sensor_fisik"` | Lencana sumber | `Sensor Fisik Darat (OpenAQ) · Diperbarui {updated_time_short}` |
| `data_source.type = "estimasi_model"` (`EC-02`) | Lencana sumber | `Estimasi Model Area (Open-Meteo) · Sensor fisik lokal sedang tidak aktif` |
| `freshness.status = "fresh"` (`< 120 menit`) | Sub-info waktu | `Data segar · Pembaruan pukul {updated_time_short}` |
| **`freshness.status = "stale_warning"` (`120-360 menit` / `EC-03`)** | **Pita peringatan kuning** | `Data terakhir diperbarui sekitar {age_hours} jam lalu ({updated_time_short}). Tetap perhatikan perubahan cuaca mendadak di sekitarmu.` |
| **`freshness.status = "stale_critical"` (`> 360 menit` / `EC-03`)** | **Layar aman (skor presisi disembunyikan)** | **Tajuk:** `Pembaruan Data Sedang Tertunda`<br>**Isi:** `Untuk menjaga akurasi, kami menyembunyikan skor presisi sementara karena pembaruan jadwal terakhir sudah lewat lebih dari 6 jam.`<br>**Tombol:** `Muat Ulang Jadwal` |

> **Aturan Penampilan Angka Skor saat `stale_critical`:** Komponen frontend wajib menyembunyikan angka skor (`86/100`) dan daftar rekomendasi jam presisi saat `freshness.status = "stale_critical"` agar pengguna tidak mengira jadwal lama sebagai kondisi jam saat ini.

### 3.5 Tombol Bagikan ke WhatsApp & Salin Jadwal (`FR-05`)

| State / Elemen | Teks Baku Siap Salin |
| :--- | :--- |
| Tombol aksi utama (Web Share API / tautan `wa.me`) | `Bagikan ke WhatsApp` |
| Tombol cadangan salin teks | `Salin Teks Jadwal` |
| Umpan balik setelah tombol salin diklik | `Teks jadwal tersalin, siap ditempel ke grup.` |
| Catatan teks pesan WhatsApp | Menggunakan field `share_card.whatsapp_text` langsung dari `GET /api/v1/cities/{city_slug}/share-meta` (selaras templat `BRAND_AND_SEO_SPEC.md` untuk kondisi `ideal`, `compromise`, `no_ideal_window`, serta `Hari Ini` vs `Besok`). |

### 3.6 Tombol Feedback 1-Klik Anonim (`FR-06` & `EC-06`)

| Kondisi Interaksi | Elemen UI | Teks Baku Siap Salin |
| :--- | :--- | :--- |
| **Sebelum klik (Siap dinilai)** | Pertanyaan | `Apakah jam ini terasa nyaman di luar?` |
| **Sebelum klik** | Tombol positif (`is_comfortable: true`) | `Nyaman` |
| **Sebelum klik** | Tombol negatif (`is_comfortable: false`) | `Kurang Pas` |
| **Sedang mengirim / Optimistic UI (`< 50 ms`)** | Pesan konfirmasi instan | `Terima kasih, penilaianmu sudah tercatat untuk membantu kalibrasi jadwal berikutnya.` |
| **Sesudah klik terkunci (`jamsejuk_fb_locks_v1`)** | Penanda status terkunci | `Sudah dinilai ({pilihan_user}) untuk jam {start_local} - {end_local} {tz_label}.` |
| **Gagal jaringan / Timeout (*rollback* tombol ke keadaan sebelum klik)** | Peringatan ringan | `Penilaian belum terkirim karena koneksi terganggu. Silakan ketuk ulang beberapa saat lagi.` |
| **Kena batas laju server (`HTTP 429`)** | Peringatan ringan | `Terlalu banyak kiriman dalam satu menit. Tunggu sebentar sebelum mengirim penilaian lagi.` |
| **Respons duplikat tenang (`HTTP 200`, `duplicate_ignored: true`)** | Penanda status | `Penilaianmu untuk jam ini sudah tercatat sebelumnya.` |

### 3.7 Kondisi Galat Halaman & Pita Jam Aktif (`FR-07`)

| Kondisi | Teks Baku Siap Salin |
| :--- | :--- |
| Tajuk pita skor per jam (`hourly_strip`) | `Perbandingan Skor per Jam ({tz_label})` |
| Catatan kaki pita skor per jam | `Ketuk angka atau istilah di atas untuk melihat penjelasan singkatnya.` |
| Kota tidak ditemukan (`404`) | **Tajuk:** `Kota Belum Tersedia di JamSejuk`<br>**Isi:** `Cakupan awal JamSejuk saat ini melayani 9 kota di Indonesia. Pilih salah satu kota tersedia di bawah ini.`<br>**Tombol:** `Kembali ke Jakarta` |
| Server atau jaringan gagal total (`503` / offline) | **Tajuk:** `Jadwal Sedang Tidak Terjangkau`<br>**Isi:** `Koneksi ke server jadwal sedang terganggu. Periksa jaringan internetmu lalu coba muat ulang.`<br>**Tombol:** `Coba Muat Ulang` |

---

## 4. Daftar Periksa Kesiapan Salin untuk Fase 2 (`frontend/` & `backend/`)

- [ ] Seluruh label tombol, tajuk, dan *tooltip* di `frontend/src/` mengambil string dari satu berkas konstanta terpusat (misalnya `frontend/src/lib/copy.ts`) yang disalin 1:1 dari dokumen ini.
- [ ] Nilai `badge_text` pada `gold_daily_decisions` di `pipeline/` dan `backend/` selaras dengan label `Sensor Fisik Darat (OpenAQ)` dan `Estimasi Model Area (Open-Meteo)`.
- [ ] Tidak ada pemanggilan `new Date().toLocaleTimeString()` di sisi klien untuk menimpa label `WIB`/`WITA`/`WIT` dari API.
