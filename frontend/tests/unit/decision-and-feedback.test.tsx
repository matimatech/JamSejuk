import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SWRConfig } from "swr";
import { describe, expect, it, vi } from "vitest";
import { OneClickFeedbackBox } from "@/components/actions/OneClickFeedbackBox";
import { FreshnessBanner } from "@/components/decision/FreshnessBanner";
import { HeroDecisionCard } from "@/components/decision/HeroDecisionCard";
import { DecisionWorkspace } from "@/components/workspace/DecisionWorkspace";
import { V1_FALLBACK_CITY_LIST } from "@/lib/constants";
import { getFeedbackLock } from "@/lib/storage";
import type { RecommendationResponse } from "@/types/api";

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
  }),
}));

function buildBaseRecommendation(
  overrides?: Partial<RecommendationResponse>
): RecommendationResponse {
  return {
    city: {
      slug: "bandung",
      name: "Bandung",
      province: "Jawa Barat",
      timezone: "Asia/Jakarta",
      tz_label: "WIB",
    },
    activity: "olahraga_lari",
    horizon: {
      mode: "hari_ini",
      label: "Hari Ini",
      target_date_local: "2026-12-16",
    },
    freshness: {
      updated_at_utc: "2026-12-16T08:04:00Z",
      updated_at_local: "2026-12-16T15:04:00+07:00",
      updated_time_short: "15:04 WIB",
      age_minutes: 18,
      status: "fresh",
    },
    data_source: {
      type: "sensor_fisik",
      fallback_active: false,
      badge_text: "Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo",
    },
    decision_status: "ideal",
    best_windows: [
      {
        rank: 1,
        start_local: "16:00",
        end_local: "18:00",
        hour_slot_utc: "2026-12-16T09:00:00Z",
        comfort_score: 86,
        reason_text: "Suhu mulai teduh & polusi sore menurun.",
        metrics: {
          apparent_temp_c: 26.4,
          us_aqi: 58,
          pm25_ugm3: 15.2,
          rain_prob_pct: 10,
          uv_index: 1.8,
          wind_kmh: 12.0,
        },
      },
    ],
    least_risk_window: null,
    avoid_windows: [
      {
        start_local: "11:00",
        end_local: "14:00",
        worst_score: 32,
        reason_text: "Hindari dulu: suhu siang menyengat & peluang hujan tinggi.",
      },
    ],
    hourly_strip: [
      {
        hour_local: "16:00",
        hour_slot_utc: "2026-12-16T09:00:00Z",
        comfort_score: 88,
        is_safety_capped: false,
        apparent_temp_c: 26.6,
        us_aqi: 56,
        rain_prob_pct: 10,
      },
    ],
    ...overrides,
  };
}

describe("FE-UT-03 & FE-UT-04: State no_ideal_window, stale_warning, stale_critical, & feedback rollback", () => {
  it("EC-01 (no_ideal_window): menyembunyikan klaim Jam Paling Nyaman dan menampilkan peringatan dalam ruang + Jam Paling Minim Risiko", () => {
    const badDayRec = buildBaseRecommendation({
      decision_status: "no_ideal_window",
      best_windows: [],
      least_risk_window: {
        rank: 1,
        start_local: "05:00",
        end_local: "07:00",
        hour_slot_utc: "2026-12-15T22:00:00Z",
        comfort_score: 41,
        reason_text: "Hujan reda sesaat namun udara masih cukup lembap.",
        metrics: {
          apparent_temp_c: 27.5,
          us_aqi: 118,
          pm25_ugm3: 42.0,
          rain_prob_pct: 45,
          uv_index: 1.0,
          wind_kmh: 14.0,
        },
      },
    });

    render(<HeroDecisionCard recommendation={badDayRec} />);

    expect(screen.queryByText(/Jam Paling Nyaman/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Opsi Paling Lumayan/i)).not.toBeInTheDocument();

    expect(
      screen.getByRole("heading", {
        name: "Tidak Ada Jendela Ideal di Luar Hari Ini",
      })
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Sebaiknya pilih aktivitas di dalam ruang dulu/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", {
        name: "Jam Paling Minim Risiko (Jika Terpaksa Keluar)",
      })
    ).toBeInTheDocument();
    expect(screen.getByText("05:00 - 07:00 WIB")).toBeInTheDocument();
  });

  it("EC-03 (stale_warning & stale_critical): menampilkan pita kuning pada 2-6 jam, serta menyembunyikan skor & feedback saat > 6 jam", () => {
    const warningRec = buildBaseRecommendation({
      freshness: {
        updated_at_utc: "2026-12-16T05:04:00Z",
        updated_at_local: "2026-12-16T12:04:00+07:00",
        updated_time_short: "12:04 WIB",
        age_minutes: 185,
        status: "stale_warning",
      },
    });

    const { unmount } = render(
      <FreshnessBanner freshness={warningRec.freshness} />
    );
    expect(
      screen.getByText(/Data terakhir diperbarui sekitar 3 jam lalu \(12:04 WIB\)/i)
    ).toBeInTheDocument();
    unmount();

    const criticalRec = buildBaseRecommendation({
      freshness: {
        updated_at_utc: "2026-12-16T01:04:00Z",
        updated_at_local: "2026-12-16T08:04:00+07:00",
        updated_time_short: "08:04 WIB",
        age_minutes: 420,
        status: "stale_critical",
      },
    });

    render(
      <SWRConfig value={{ provider: () => new Map() }}>
        <DecisionWorkspace
          initialCities={V1_FALLBACK_CITY_LIST}
          initialCitySlug="bandung"
          initialActivity="olahraga_lari"
          initialRecommendation={criticalRec}
          routeMode="city_page"
        />
      </SWRConfig>
    );

    // Layar aman stale_critical muncul
    expect(
      screen.getByRole("heading", { name: "Pembaruan Data Sedang Tertunda" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Muat Ulang Jadwal" })
    ).toBeInTheDocument();

    // Skor presisi (86), jam rekomendasi (16:00 - 18:00 WIB), dan kotak feedback wajib disembunyikan!
    expect(screen.queryByText("16:00 - 18:00 WIB")).not.toBeInTheDocument();
    expect(
      screen.queryByText("Apakah jam ini terasa nyaman di luar?")
    ).not.toBeInTheDocument();
  });

  it("FR-06 (Feedback 1-Klik): mengunci tombol secara optimistic (< 50ms) dan melakukan rollback otomatis saat pengiriman gagal", async () => {
    const rec = buildBaseRecommendation();
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            error: {
              code: "SERVICE_UNAVAILABLE",
              message: "Database sedang sibuk",
            },
          }),
          { status: 503, headers: { "Content-Type": "application/json" } }
        )
      );

    // Buat promise tertahan untuk membuktikan penguncian optimistic terjadi instan sebelum jaringan selesai
    let rejectNetwork!: (reason?: unknown) => void;
    fetchSpy.mockImplementationOnce(
      () =>
        new Promise<Response>((_, reject) => {
          rejectNetwork = reject;
        })
    );

    const { unmount } = render(<OneClickFeedbackBox recommendation={rec} />);

    // Skenario 1: Server membalas 503 -> harus rollback lock dan memulihkan tombol
    fireEvent.click(screen.getByRole("button", { name: "Nyaman" }));

    await waitFor(() => {
      expect(
        screen.getByRole("alert")
      ).toHaveTextContent(
        "Penilaian belum terkirim karena koneksi terganggu. Silakan ketuk ulang beberapa saat lagi."
      );
    });
    expect(
      getFeedbackLock("bandung", "olahraga_lari", "2026-12-16T09:00:00Z")
    ).toBeNull();
    expect(screen.getByRole("button", { name: "Nyaman" })).toBeInTheDocument();
    unmount();

    // Skenario 2: Saat jaringan masih menggantung, UI & localStorage langsung terkunci seketika
    render(<OneClickFeedbackBox recommendation={rec} />);
    fireEvent.click(screen.getByRole("button", { name: "Kurang Pas" }));

    expect(
      getFeedbackLock("bandung", "olahraga_lari", "2026-12-16T09:00:00Z")
    ).not.toBeNull();
    expect(
      screen.getByText(
        "Terima kasih, penilaianmu sudah tercatat untuk membantu kalibrasi jadwal berikutnya."
      )
    ).toBeInTheDocument();

    // Ketika jaringan akhirnya putus, kunci kembali dilepas
    rejectNetwork(new Error("Network offline"));
    await waitFor(() => {
      expect(
        getFeedbackLock("bandung", "olahraga_lari", "2026-12-16T09:00:00Z")
      ).toBeNull();
    });

    fetchSpy.mockRestore();
  });

  it("FR-07 (Tooltip Ramah Awam): menampilkan penjelasan 1 kalimat dari kamus microcopy saat ikon info diketuk", () => {
    const rec = buildBaseRecommendation();
    render(<HeroDecisionCard recommendation={rec} />);

    const pm25InfoBtn = screen.getByRole("button", {
      name: "Penjelasan PM2.5",
    });
    fireEvent.click(pm25InfoBtn);

    expect(screen.getByRole("tooltip")).toHaveTextContent(
      "Butiran debu sangat halus yang melayang di udara; makin rendah angkanya, makin ringan dan nyaman udara untuk dihirup saat beraktivitas."
    );
  });
});
