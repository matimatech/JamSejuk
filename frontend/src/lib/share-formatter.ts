// src/lib/share-formatter.ts
// Pembentuk metadata SEO & teks berbagi WhatsApp deterministik tanpa jeda jaringan
// Mengacu 1:1 pada docs/growth/BRAND_AND_SEO_SPEC.md Bab 2.3 & Bab 3.3

import { V1_CITY_MAP } from "@/lib/constants";
import {
  ACTIVITY_LABELS,
  ACTIVITY_SHORT_SEO_LABELS,
  UI_COPY,
} from "@/lib/copy";
import type {
  ActivityMode,
  CitySlug,
  RecommendationResponse,
  ShareMetaResponse,
} from "@/types/api";

export function getSiteBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_SITE_URL || "https://jamsejuk.id";
  return raw.replace(/\/+$/, "");
}

function toDotHour(hhmm: string): string {
  return hhmm.replace(":", ".");
}

/**
 * Membentuk kode slot 'YYYYMMDDHH' dari string waktu lokal kota
 * (misal '2026-12-16T15:04:00+07:00' -> '2026121615') murni via regex string.
 */
export function deriveSlotVersionFromRecommendation(
  rec: RecommendationResponse
): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2})/.exec(
    rec.freshness.updated_at_local
  );
  if (m) {
    return `${m[1]}${m[2]}${m[3]}${m[4]}`;
  }
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(rec.horizon.target_date_local);
  const h =
    rec.best_windows[0]?.start_local.slice(0, 2) ??
    rec.least_risk_window?.start_local.slice(0, 2) ??
    "06";
  if (d) {
    return `${d[1]}${d[2]}${d[3]}${h}`;
  }
  return "v1";
}

/**
 * Menyusun ShareMetaResponse lokal yang identik dengan templat BRAND_AND_SEO_SPEC.md
 * sehingga tombol Bagikan ke WhatsApp dapat mengeksekusi navigator.share() secara
 * sinkron di dalam gestur ketukan (0 ms, bebas NotAllowedError di iOS/Android).
 */
export function buildFallbackShareMetaFromRecommendation(
  rec: RecommendationResponse
): ShareMetaResponse {
  const siteBase = getSiteBaseUrl();
  const citySlug = rec.city.slug;
  const cityName = rec.city.name;
  const tz = rec.city.tz_label;
  const activity = rec.activity;
  const activityLabel = ACTIVITY_LABELS[activity];
  const activityShort = ACTIVITY_SHORT_SEO_LABELS[activity];
  const horizonShort = rec.horizon.mode === "besok" ? "Besok" : "Hari Ini";
  const slotVersion = deriveSlotVersionFromRecommendation(rec);
  const shareUrl = `${siteBase}/kota/${citySlug}?activity=${activity}&slot=${slotVersion}`;
  const ogImagePath = `/api/og?city=${citySlug}&activity=${activity}&slot=${slotVersion}`;
  const sourceBadge =
    rec.data_source.type === "sensor_fisik"
      ? "Sensor Fisik Darat"
      : "Estimasi Model Area";

  const topWindow = rec.best_windows[0] ?? null;
  const leastRisk = rec.least_risk_window;
  const firstAvoid = rec.avoid_windows[0] ?? null;
  const avoidSummary = firstAvoid
    ? `${firstAvoid.start_local} - ${firstAvoid.end_local} ${tz}`
    : null;

  if (rec.decision_status === "ideal" && topWindow) {
    const startDot = toDotHour(topWindow.start_local);
    const endDot = toDotHour(topWindow.end_local);
    const title = `JamSejuk ${cityName} ${horizonShort}: Jam Terbaik ${activityShort} ${startDot}-${endDot} ${tz}`;
    const avoidSentence = firstAvoid
      ? `Hindari ${toDotHour(firstAvoid.start_local)}-${toDotHour(firstAvoid.end_local)} ${tz}.`
      : `Cocok untuk ${activityLabel} di luar ruang.`;
    const description = `Skor kenyamanan ${topWindow.comfort_score}/100 (${topWindow.reason_text}) ${avoidSentence} Cek jadwal cuaca & udara luar ruang tanpa login.`;
    const avoidLine = firstAvoid
      ? `\n- Sebaiknya hindari: ${toDotHour(firstAvoid.start_local)} - ${toDotHour(firstAvoid.end_local)} ${tz}`
      : "";
    const whatsappText =
      `JamSejuk ${cityName} ${horizonShort} (Mode: ${activityLabel.replace(" / ", "/")})\n` +
      `- Jam paling nyaman: ${startDot} - ${endDot} ${tz} (Skor ${topWindow.comfort_score}/100)\n` +
      `- Alasan: ${topWindow.reason_text}` +
      `${avoidLine}\n` +
      `Cek jadwal kotamu (tanpa login): ${shareUrl}`;

    return {
      city_slug: citySlug,
      city_name: cityName,
      tz_label: tz,
      activity,
      activity_label: activityLabel,
      horizon_mode: rec.horizon.mode,
      horizon_label: rec.horizon.label,
      decision_status: "ideal",
      slot_version: slotVersion,
      seo: {
        title,
        description,
        canonical_path: `/kota/${citySlug}`,
      },
      share_card: {
        og_image_path: ogImagePath,
        headline_window: `${topWindow.start_local} - ${topWindow.end_local} ${tz}`,
        headline_score: topWindow.comfort_score,
        headline_reason: topWindow.reason_text,
        avoid_summary: avoidSummary,
        source_badge: sourceBadge,
        whatsapp_text: whatsappText,
      },
    };
  }

  if (rec.decision_status === "compromise" && topWindow) {
    const startDot = toDotHour(topWindow.start_local);
    const endDot = toDotHour(topWindow.end_local);
    const title = `JamSejuk ${cityName} ${horizonShort}: Jam Cukup Nyaman ${startDot}-${endDot} ${tz}`;
    const description = `Opsi paling lumayan pukul ${startDot}-${endDot} ${tz} (Skor ${topWindow.comfort_score}/100: ${topWindow.reason_text}) Cek kondisi cuaca & kualitas udara sebelum keluar rumah.`;
    const avoidLine = firstAvoid
      ? `\n- Sebaiknya hindari: ${toDotHour(firstAvoid.start_local)} - ${toDotHour(firstAvoid.end_local)} ${tz}`
      : "";
    const whatsappText =
      `JamSejuk ${cityName} ${horizonShort} (Mode: ${activityLabel.replace(" / ", "/")})\n` +
      `- Opsi paling lumayan: ${startDot} - ${endDot} ${tz} (Skor ${topWindow.comfort_score}/100)\n` +
      `- Catatan: ${topWindow.reason_text}` +
      `${avoidLine}\n` +
      `Cek pembaruan tiap jam (tanpa login): ${shareUrl}`;

    return {
      city_slug: citySlug,
      city_name: cityName,
      tz_label: tz,
      activity,
      activity_label: activityLabel,
      horizon_mode: rec.horizon.mode,
      horizon_label: rec.horizon.label,
      decision_status: "compromise",
      slot_version: slotVersion,
      seo: {
        title,
        description,
        canonical_path: `/kota/${citySlug}`,
      },
      share_card: {
        og_image_path: ogImagePath,
        headline_window: `${topWindow.start_local} - ${topWindow.end_local} ${tz}`,
        headline_score: topWindow.comfort_score,
        headline_reason: topWindow.reason_text,
        avoid_summary: avoidSummary,
        source_badge: sourceBadge,
        whatsapp_text: whatsappText,
      },
    };
  }

  // Status no_ideal_window (Hari Buruk Seharian)
  const leastWindowLabel = leastRisk
    ? `${leastRisk.start_local} - ${leastRisk.end_local} ${tz}`
    : `Pantau berkala (${tz})`;
  const leastDotLabel = leastRisk
    ? `${toDotHour(leastRisk.start_local)} - ${toDotHour(leastRisk.end_local)} ${tz}`
    : `Pantau berkala (${tz})`;
  const leastScore = leastRisk?.comfort_score ?? 0;
  const leastReason =
    leastRisk?.reason_text ??
    "Sebaiknya pilih aktivitas di dalam ruang dulu.";

  const title = `JamSejuk ${cityName} ${horizonShort}: Cek Cuaca & Udara Luar Ruang`;
  const description = leastRisk
    ? `Cuaca dan udara luar ${cityName} kurang ideal seharian. Jika terpaksa keluar, pilih ${toDotHour(leastRisk.start_local)}-${toDotHour(leastRisk.end_local)} ${tz} (Skor ${leastScore}/100).`
    : `Cuaca dan udara luar ${cityName} kurang ideal seharian. Cek jadwal cuaca & kualitas udara terbaru sebelum keluar rumah.`;

  const whatsappText =
    `JamSejuk ${cityName} ${horizonShort} (Mode: ${activityLabel.replace(" / ", "/")})\n` +
    `- Info kondisi: Belum ada jam yang ideal di luar ruang ${horizonShort.toLowerCase()}, lebih nyaman beraktivitas di dalam ruang.\n` +
    (leastRisk
      ? `- Jika terpaksa keluar, jam paling minim risiko: ${leastDotLabel} (Skor ${leastScore}/100)\n`
      : "") +
    `- Pantau jadwal besok atau kondisi terbaru: ${shareUrl}`;

  return {
    city_slug: citySlug,
    city_name: cityName,
    tz_label: tz,
    activity,
    activity_label: activityLabel,
    horizon_mode: rec.horizon.mode,
    horizon_label: rec.horizon.label,
    decision_status: "no_ideal_window",
    slot_version: slotVersion,
    seo: {
      title,
      description,
      canonical_path: `/kota/${citySlug}`,
    },
    share_card: {
      og_image_path: ogImagePath,
      headline_window: leastWindowLabel,
      headline_score: leastScore,
      headline_reason: leastReason,
      avoid_summary: avoidSummary,
      source_badge: sourceBadge,
      whatsapp_text: whatsappText,
    },
  };
}

/**
 * Metadata SEO statis aman saat build / CI berjalan ketika FastAPI port 8000 belum dinyalakan.
 */
export function buildOfflineStaticCitySeo(
  citySlug: CitySlug,
  activity: ActivityMode
): {
  title: string;
  description: string;
  canonicalUrl: string;
  ogImageUrl: string;
} {
  const siteBase = getSiteBaseUrl();
  const city = V1_CITY_MAP[citySlug];
  const activityLabel = ACTIVITY_LABELS[activity];
  return {
    title: `JamSejuk ${city.name}: Jadwal Cuaca & Kualitas Udara Luar Ruang (${city.tz_label})`,
    description: `${UI_COPY.brandSlogan} di ${city.name}, ${city.province} untuk ${activityLabel}. Cek jam terbaik olahraga, komuter motor, dan keluarga tanpa login.`,
    canonicalUrl: `${siteBase}/kota/${city.slug}`,
    ogImageUrl: `${siteBase}/api/og?city=${city.slug}&activity=${activity}&slot=static`,
  };
}
