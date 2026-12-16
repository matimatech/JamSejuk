import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { HeroDecisionCard } from "@/components/decision/HeroDecisionCard";
import { HourlyStripSection } from "@/components/decision/HourlyStripSection";
import { formatTargetDateLocal } from "@/lib/format";
import type { RecommendationResponse } from "@/types/api";

function makeTimezoneSample(
  overrides?: Partial<RecommendationResponse>
): RecommendationResponse {
  return {
    city: {
      slug: "jayapura",
      name: "Jayapura",
      province: "Papua",
      timezone: "Asia/Jayapura",
      tz_label: "WIT",
    },
    activity: "olahraga_lari",
    horizon: {
      mode: "besok",
      label: "Rekomendasi Besok",
      target_date_local: "2026-12-17",
    },
    freshness: {
      updated_at_utc: "2026-12-16T12:15:00Z",
      updated_at_local: "2026-12-16T21:15:00+09:00",
      updated_time_short: "21:15 WIT",
      age_minutes: 12,
      status: "fresh",
    },
    data_source: {
      type: "estimasi_model",
      fallback_active: true,
      badge_text: "Estimasi Model Area (Open-Meteo)",
    },
    decision_status: "ideal",
    best_windows: [
      {
        rank: 1,
        start_local: "06:00",
        end_local: "08:00",
        // Sengaja 21:00Z (yang jika dikonversi ke WIB akan berubah menjadi 04:00!)
        hour_slot_utc: "2026-12-16T21:00:00Z",
        comfort_score: 89,
        reason_text: "Udara pagi bersih & sinar UV masih ramah.",
        metrics: {
          apparent_temp_c: 25.2,
          us_aqi: 38,
          pm25_ugm3: 9.1,
          rain_prob_pct: 10,
          uv_index: 1.4,
          wind_kmh: 9.0,
        },
      },
    ],
    least_risk_window: null,
    avoid_windows: [
      {
        start_local: "11:00",
        end_local: "14:00",
        worst_score: 34,
        reason_text: "Hindari dulu: sinar UV siang sangat terik.",
      },
    ],
    hourly_strip: [
      {
        hour_local: "06:00",
        hour_slot_utc: "2026-12-16T21:00:00Z",
        comfort_score: 90,
        is_safety_capped: false,
        apparent_temp_c: 24.9,
        us_aqi: 36,
        rain_prob_pct: 10,
      },
      {
        hour_local: "07:00",
        hour_slot_utc: "2026-12-16T22:00:00Z",
        comfort_score: 88,
        is_safety_capped: false,
        apparent_temp_c: 25.5,
        us_aqi: 40,
        rain_prob_pct: 10,
      },
    ],
    ...overrides,
  };
}

describe("FE-UT-02: Aturan keras anti-konversi zona waktu browser (WIB/WITA/WIT & Horison Besok)", () => {
  it("menampilkan string jam asli WIT (Jayapura) dan lencana Rekomendasi Besok tanpa digeser ke timezone lokal mesin penguji", () => {
    const sample = makeTimezoneSample();
    render(
      <>
        <HeroDecisionCard recommendation={sample} />
        <HourlyStripSection
          hourlyStrip={sample.hourly_strip}
          tzLabel={sample.city.tz_label}
        />
      </>
    );

    // Jam WIT wajib tampil persis 06:00 - 08:00 WIT (bukan 04:00 WIB atau 21:00 UTC)
    expect(screen.getByText("06:00 - 08:00 WIT")).toBeInTheDocument();
    expect(screen.getByText("11:00 - 14:00 WIT")).toBeInTheDocument();
    expect(screen.getByText(/21:15 WIT/)).toBeInTheDocument();

    // Horison malam >= 21:00 wajib menampilkan lencana & judul Rekomendasi Besok
    expect(screen.getByText("Rekomendasi Besok")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Rekomendasi Besok (Jayapura)" })
    ).toBeInTheDocument();

    // Pita skor per jam menampilkan hour_local apa adanya dengan label WIT
    expect(
      screen.getByRole("heading", { name: "Perbandingan Skor per Jam (WIT)" })
    ).toBeInTheDocument();
    expect(screen.getByText("06:00")).toBeInTheDocument();
    expect(screen.getByText("07:00")).toBeInTheDocument();
  });

  it("menampilkan string jam asli WITA (Denpasar) dan format tanggal lokal deterministik bebas geser hari", () => {
    const denpasarSample = makeTimezoneSample({
      city: {
        slug: "denpasar",
        name: "Denpasar",
        province: "Bali",
        timezone: "Asia/Makassar",
        tz_label: "WITA",
      },
      horizon: {
        mode: "hari_ini",
        label: "Hari Ini",
        target_date_local: "2026-12-16",
      },
      freshness: {
        updated_at_utc: "2026-12-16T08:04:00Z",
        updated_at_local: "2026-12-16T16:04:00+08:00",
        updated_time_short: "16:04 WITA",
        age_minutes: 15,
        status: "fresh",
      },
    });

    render(<HeroDecisionCard recommendation={denpasarSample} />);
    expect(screen.getByText("06:00 - 08:00 WITA")).toBeInTheDocument();
    expect(screen.getByText(/16:04 WITA/)).toBeInTheDocument();
    expect(formatTargetDateLocal("2026-12-16")).toBe("Rab, 16 Des 2026");
    expect(formatTargetDateLocal("2026-12-17")).toBe("Kam, 17 Des 2026");
  });
});
