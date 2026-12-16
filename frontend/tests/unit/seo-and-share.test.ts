import { describe, expect, it } from "vitest";
import robots from "@/app/robots";
import sitemap from "@/app/sitemap";
import { buildFallbackShareMetaFromRecommendation } from "@/lib/share-formatter";
import type { RecommendationResponse } from "@/types/api";

function makeShareSample(
  overrides?: Partial<RecommendationResponse>
): RecommendationResponse {
  return {
    city: {
      slug: "surabaya",
      name: "Surabaya",
      province: "Jawa Timur",
      timezone: "Asia/Jakarta",
      tz_label: "WIB",
    },
    activity: "komuter_motor",
    horizon: {
      mode: "hari_ini",
      label: "Hari Ini",
      target_date_local: "2026-12-16",
    },
    freshness: {
      updated_at_utc: "2026-12-16T08:04:00Z",
      updated_at_local: "2026-12-16T15:04:00+07:00",
      updated_time_short: "15:04 WIB",
      age_minutes: 10,
      status: "fresh",
    },
    data_source: {
      type: "estimasi_model",
      fallback_active: true,
      badge_text: "Estimasi Model Area (Open-Meteo)",
    },
    decision_status: "no_ideal_window",
    best_windows: [],
    least_risk_window: {
      rank: 1,
      start_local: "05:00",
      end_local: "07:00",
      hour_slot_utc: "2026-12-15T22:00:00Z",
      comfort_score: 41,
      reason_text: "Peluang hujan paling ringan di pagi awal.",
      metrics: {
        apparent_temp_c: 28.1,
        us_aqi: 95,
        pm25_ugm3: 33.0,
        rain_prob_pct: 40,
        uv_index: 1.1,
        wind_kmh: 16.0,
      },
    },
    avoid_windows: [],
    hourly_strip: [],
    ...overrides,
  };
}

describe("FE-UT-05: SEO, robots.txt (/api/og diizinkan), sitemap 9 kota, & templat berbagi WhatsApp", () => {
  it("mengizinkan bot merayapi /, /kota/, dan /api/og pada robots.txt serta memuat 10 URL di sitemap", async () => {
    const robotsCfg = robots();
    expect(robotsCfg.rules).toEqual([
      {
        userAgent: "*",
        allow: ["/", "/kota/", "/api/og"],
        disallow: ["/api/v1/internal/"],
      },
    ]);

    const entries = await sitemap();
    expect(entries).toHaveLength(10); // 1 beranda + 9 halaman kota V1
    expect(entries.some((e) => e.url.endsWith("/kota/jayapura"))).toBe(true);
    expect(entries.some((e) => e.url.endsWith("/kota/makassar"))).toBe(true);
  });

  it("menyusun teks berbagi WhatsApp dan parameter slot=YYYYMMDDHH sesuai kondisi no_ideal_window dan horison Besok", () => {
    const meta = buildFallbackShareMetaFromRecommendation(
      makeShareSample({
        horizon: {
          mode: "besok",
          label: "Rekomendasi Besok",
          target_date_local: "2026-12-17",
        },
      })
    );

    expect(meta.slot_version).toBe("2026121615");
    expect(meta.seo.canonical_path).toBe("/kota/surabaya");
    expect(meta.share_card.og_image_path).toBe(
      "/api/og?city=surabaya&activity=komuter_motor&slot=2026121615"
    );
    expect(meta.share_card.whatsapp_text).toContain("JamSejuk Surabaya Besok");
    expect(meta.share_card.whatsapp_text).toContain(
      "jam paling minim risiko: 05.00 - 07.00 WIB (Skor 41/100)"
    );
  });
});
