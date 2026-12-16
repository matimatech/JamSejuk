// src/lib/format.ts
// Pembantu format tampilan murni berbasis string yang 100% bebas konversi timezone browser (NFR-03 & EC-05)

import type { TimezoneLabel } from "@/types/api";

const INDONESIAN_DAYS = [
  "Min",
  "Sen",
  "Sel",
  "Rab",
  "Kam",
  "Jum",
  "Sab",
] as const;

const INDONESIAN_MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "Mei",
  "Jun",
  "Jul",
  "Agu",
  "Sep",
  "Okt",
  "Nov",
  "Des",
] as const;

/**
 * Merender rentang jam lokal kota tujuan apa adanya dari string API
 * tanpa pernah memakai timezone perangkat pengunjung.
 */
export function formatLocalWindowRange(
  startLocal: string,
  endLocal: string,
  tzLabel: TimezoneLabel
): string {
  return `${startLocal} - ${endLocal} ${tzLabel}`;
}

/**
 * Mengubah string tanggal lokal kota 'YYYY-MM-DD' menjadi label ramah baca
 * (contoh: 'Rab, 16 Des 2026') murni lewat aritmetika kalender UTC tanpa
 * risiko geser mundur 1 hari pada browser berzona waktu barat.
 */
export function formatTargetDateLocal(isoLocalDate: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoLocalDate.trim());
  if (!match) {
    return isoLocalDate;
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (month < 1 || month > 12 || day < 1 || day > 31) {
    return isoLocalDate;
  }
  const utcCalendarDay = new Date(Date.UTC(year, month - 1, day)).getUTCDay();
  const dayName = INDONESIAN_DAYS[utcCalendarDay] ?? "";
  const monthName = INDONESIAN_MONTHS[month - 1] ?? "";
  return `${dayName}, ${day} ${monthName} ${year}`;
}

/**
 * Menghitung pembulatan usia jam untuk pita stale_warning (minimal 2 jam).
 */
export function computeStaleAgeHours(ageMinutes: number): number {
  return Math.max(2, Math.round(ageMinutes / 60));
}

/**
 * Menentukan kelas warna skor untuk pita skor per jam (hourly_strip)
 * selaras token warna resmi BRAND_AND_SEO_SPEC.md.
 */
export function getScoreToneClasses(
  score: number,
  isSafetyCapped: boolean
): {
  badgeBg: string;
  badgeFg: string;
  border: string;
} {
  if (isSafetyCapped || score < 50) {
    return {
      badgeBg: "bg-status-caution-bg",
      badgeFg: "text-status-caution-fg",
      border: "border-red-200",
    };
  }
  if (score >= 75) {
    return {
      badgeBg: "bg-status-ideal-bg",
      badgeFg: "text-status-ideal-fg",
      border: "border-emerald-200",
    };
  }
  return {
    badgeBg: "bg-status-compromise-bg",
    badgeFg: "text-status-compromise-fg",
    border: "border-amber-200",
  };
}
