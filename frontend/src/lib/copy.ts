// src/lib/copy.ts
// Disalin 1:1 dari docs/ux-copy/MICROCOPY_AND_CONTENT_GUIDE.md & docs/growth/BRAND_AND_SEO_SPEC.md

import type { ActivityMode, HorizonMode, TimezoneLabel } from "@/types/api";

export type TooltipCopyKey =
  | "tooltip_pm25"
  | "tooltip_us_aqi"
  | "tooltip_apparent_temp"
  | "tooltip_comfort_score"
  | "tooltip_rain_prob"
  | "tooltip_uv_index"
  | "badge_sensor_fisik"
  | "badge_estimasi_model";

export const TOOLTIP_COPY: Record<
  TooltipCopyKey,
  { label: string; text: string }
> = {
  tooltip_pm25: {
    label: "PM2.5",
    text: "Butiran debu sangat halus yang melayang di udara; makin rendah angkanya, makin ringan dan nyaman udara untuk dihirup saat beraktivitas.",
  },
  tooltip_us_aqi: {
    label: "US AQI",
    text: "Skala ringkas 0 sampai 500 untuk membaca kebersihan udara saat ini, di mana angka di bawah 50 terasa segar dan di atas 150 sebaiknya mengurangi olahraga berat di luar.",
  },
  tooltip_apparent_temp: {
    label: "Suhu Terasa",
    text: "Suhu yang benar-benar dirasakan kulit setelah memperhitungkan kelembapan udara dan hembusan angin, sehingga lebih pas menggambarkan rasa gerah atau sejuknya.",
  },
  tooltip_comfort_score: {
    label: "Skor Kenyamanan (0-100)",
    text: "Nilai gabungan 0 sampai 100 yang menghitung kecocokan udara, suhu terasa, peluang hujan, sinar UV, dan angin khusus untuk aktivitas pilihanmu pada jam tersebut.",
  },
  tooltip_rain_prob: {
    label: "Peluang Hujan",
    text: "Perkiraan persentase kemungkinan turunnya hujan pada rentang jam tersebut di wilayah kota pilihanmu, sehingga kamu bisa memperkirakan perlu tidaknya menunda jadwal atau membawa jas hujan.",
  },
  tooltip_uv_index: {
    label: "Indeks UV",
    text: "Ukuran kekuatan sinar matahari di jam tersebut; angka 0 sampai 2 terasa teduh di kulit, sedangkan angka 6 ke atas menandakan terik yang membuat cepat silau dan gerah.",
  },
  badge_sensor_fisik: {
    label: "Sensor Fisik Darat (OpenAQ)",
    text: "Angka kualitas udara diambil langsung dari alat pengukur fisik di kota tersebut yang masih aktif mengirim pembaruan.",
  },
  badge_estimasi_model: {
    label: "Estimasi Model Area (Open-Meteo)",
    text: "Angka kualitas udara dihitung dari perkiraan model cuaca wilayah karena alat ukur fisik terdekat sedang tidak mengirim data.",
  },
};

export const ACTIVITY_LABELS: Record<ActivityMode, string> = {
  olahraga_lari: "Olahraga / Lari",
  komuter_motor: "Komuter Motor",
  santai_keluarga: "Santai / Keluarga",
};

export const ACTIVITY_SHORT_SEO_LABELS: Record<ActivityMode, string> = {
  olahraga_lari: "Olahraga",
  komuter_motor: "Komuter",
  santai_keluarga: "Keluarga",
};

export const ACTIVITY_TAGLINES: Record<ActivityMode, string> = {
  olahraga_lari:
    "Pilih jam paling segar dan teduh buat lari atau gowes hari ini.",
  komuter_motor:
    "Atur jam berangkat paling aman dari hujan deras dan angin kencang.",
  santai_keluarga:
    "Temukan waktu paling adem dan ramah anak untuk jalan santai di luar.",
};

export const UI_COPY = {
  brandName: "JamSejuk",
  brandSlogan: "Cari jam paling sejuk dan nyaman sebelum keluar rumah",
  citySelectorLabel: "Pilih Kota",
  privacyNote:
    "Kota dan mode pilihanmu tersimpan otomatis di browser ini tanpa perlu login.",

  horizon: {
    hari_ini: {
      badge: "Hari Ini",
      title: "Jadwal Nyaman Hari Ini",
      subtitle: (tzLabel: TimezoneLabel) =>
        `Menampilkan pilihan waktu terbaik pukul 05:00 - 21:00 ${tzLabel}.`,
    },
    besok: {
      badge: "Rekomendasi Besok",
      title: (cityName: string) => `Rekomendasi Besok (${cityName})`,
      subtitle: (cityName: string, tzLabel: TimezoneLabel) =>
        `Karena di ${cityName} sudah malam, jadwal ini disiapkan untuk aktivitas besok pagi hingga sore (${tzLabel}).`,
    },
  },

  decision: {
    ideal: {
      statusBadge: "Ideal",
      primaryCardTitle: "Jam Paling Nyaman",
      secondaryCardTitle: "Alternatif Nyaman",
    },
    compromise: {
      statusBadge: "Cukup Nyaman",
      primaryCardTitle: "Opsi Paling Lumayan",
      secondaryCardTitle: "Alternatif Nyaman",
      note: "Hari ini belum ada jam yang benar-benar ideal, namun sela waktu ini masih cukup nyaman untuk keluar.",
    },
    avoidTitle: "Sebaiknya Hindari",
    avoidEmpty:
      "Tidak ada rentang jam yang perlu dihindari secara khusus pada jam aktif ini.",
    noIdealWindow: {
      title: (horizonMode: HorizonMode) =>
        horizonMode === "besok"
          ? "Tidak Ada Jendela Ideal di Luar Besok"
          : "Tidak Ada Jendela Ideal di Luar Hari Ini",
      indoorAdvice: (cityName: string) =>
        `Cuaca atau kualitas udara di ${cityName} kurang bersahabat seharian. Sebaiknya pilih aktivitas di dalam ruang dulu.`,
      leastRiskTitle: "Jam Paling Minim Risiko (Jika Terpaksa Keluar)",
      leastRiskBadge: "Minim Risiko",
      leastRiskSubtitle:
        "Sela waktu paling ringan hari ini jika tetap perlu berangkat atau beraktivitas di luar.",
    },
  },

  sourceAndFreshness: {
    sensorFisikLabel: (updatedTimeShort: string) =>
      `Sensor Fisik Darat (OpenAQ) · Diperbarui ${updatedTimeShort}`,
    estimasiModelLabel:
      "Estimasi Model Area (Open-Meteo) · Sensor fisik lokal sedang tidak aktif",
    freshSubInfo: (updatedTimeShort: string) =>
      `Data segar · Pembaruan pukul ${updatedTimeShort}`,
    staleWarningBanner: (ageHours: number, updatedTimeShort: string) =>
      `Data terakhir diperbarui sekitar ${ageHours} jam lalu (${updatedTimeShort}). Tetap perhatikan perubahan cuaca mendadak di sekitarmu.`,
    staleCritical: {
      title: "Pembaruan Data Sedang Tertunda",
      body: "Untuk menjaga akurasi, kami menyembunyikan skor presisi sementara karena pembaruan jadwal terakhir sudah lewat lebih dari 6 jam.",
      button: "Muat Ulang Jadwal",
    },
  },

  share: {
    whatsappButton: "Bagikan ke WhatsApp",
    copyButton: "Salin Teks Jadwal",
    copiedConfirmation: "Teks jadwal tersalin, siap ditempel ke grup.",
  },

  feedback: {
    prompt: "Apakah jam ini terasa nyaman di luar?",
    positiveButton: "Nyaman",
    negativeButton: "Kurang Pas",
    optimisticSuccess:
      "Terima kasih, penilaianmu sudah tercatat untuk membantu kalibrasi jadwal berikutnya.",
    lockedStatus: (
      choiceLabel: string,
      startLocal: string,
      endLocal: string,
      tzLabel: TimezoneLabel
    ) =>
      `Sudah dinilai (${choiceLabel}) untuk jam ${startLocal} - ${endLocal} ${tzLabel}.`,
    networkErrorRollback:
      "Penilaian belum terkirim karena koneksi terganggu. Silakan ketuk ulang beberapa saat lagi.",
    rateLimitErrorRollback:
      "Terlalu banyak kiriman dalam satu menit. Tunggu sebentar sebelum mengirim penilaian lagi.",
    duplicateIgnoredStatus:
      "Penilaianmu untuk jam ini sudah tercatat sebelumnya.",
  },

  hourlyStrip: {
    title: (tzLabel: TimezoneLabel) =>
      `Perbandingan Skor per Jam (${tzLabel})`,
    footerNote:
      "Ketuk angka atau istilah di atas untuk melihat penjelasan singkatnya.",
  },

  errors: {
    cityNotFound: {
      title: "Kota Belum Tersedia di JamSejuk",
      body: "Cakupan awal JamSejuk saat ini melayani 9 kota di Indonesia. Pilih salah satu kota tersedia di bawah ini.",
      button: "Kembali ke Jakarta",
    },
    serverUnreachable: {
      title: "Jadwal Sedang Tidak Terjangkau",
      body: "Koneksi ke server jadwal sedang terganggu. Periksa jaringan internetmu lalu coba muat ulang.",
      button: "Coba Muat Ulang",
    },
  },
} as const;
