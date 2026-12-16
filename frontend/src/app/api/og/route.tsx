// src/app/api/og/route.tsx
// Generator kartu gambar WhatsApp & Open Graph (1200x630 PNG) via next/og
// Mendukung varian ideal, compromise, no_ideal_window, serta kartu fallback anti-500 (ADR-002)

import { ImageResponse } from "next/og";
import type { NextRequest } from "next/server";
import { fetchShareMetaServer } from "@/lib/api-client";
import {
  resolveActivityMode,
  resolveCitySlug,
  V1_CITY_MAP,
} from "@/lib/constants";
import { ACTIVITY_LABELS, UI_COPY } from "@/lib/copy";

export const runtime = "edge";

const OG_CACHE_HEADERS = {
  "Cache-Control":
    "public, max-age=900, s-maxage=900, stale-while-revalidate=2700",
};

function renderStaticFallbackOgImage(
  cityName: string,
  tzLabel: string,
  activityLabel: string
): ImageResponse {
  return new ImageResponse(
    (
      <div
        style={{
          width: "1200px",
          height: "630px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "64px",
          backgroundColor: "#F4F8FA",
          color: "#0F172A",
          fontFamily: "sans-serif",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            borderBottom: "2px solid #CBD5E1",
            paddingBottom: "24px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                backgroundColor: "#0F766E",
                color: "#FFFFFF",
                fontSize: "28px",
                fontWeight: 800,
                padding: "10px 22px",
                borderRadius: "16px",
              }}
            >
              JamSejuk
            </div>
            <span
              style={{
                fontSize: "24px",
                color: "#475569",
                fontWeight: 600,
              }}
            >
              Asisten Jam Keluar Rumah
            </span>
          </div>

          <div
            style={{
              display: "flex",
              backgroundColor: "#CCFBF1",
              color: "#0F766E",
              fontSize: "22px",
              fontWeight: 700,
              padding: "10px 22px",
              borderRadius: "999px",
            }}
          >
            {`Mode: ${activityLabel}`}
          </div>
        </div>

        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: "18px",
            backgroundColor: "#FFFFFF",
            padding: "44px",
            borderRadius: "28px",
            border: "2px solid #E2E8F0",
          }}
        >
          <span
            style={{
              fontSize: "24px",
              fontWeight: 800,
              color: "#0F766E",
              letterSpacing: "1px",
            }}
          >
            {`${cityName.toUpperCase()} (${tzLabel})`}
          </span>
          <span
            style={{
              fontSize: "46px",
              fontWeight: 800,
              color: "#0F172A",
              lineHeight: 1.2,
            }}
          >
            {UI_COPY.brandSlogan}
          </span>
          <span
            style={{
              fontSize: "26px",
              color: "#475569",
            }}
          >
            Ketuk tautan untuk cek jadwal cuaca dan kualitas udara terbaru tanpa
            login.
          </span>
        </div>

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontSize: "22px",
            color: "#475569",
            borderTop: "2px solid #CBD5E1",
            paddingTop: "20px",
          }}
        >
          <span>Prakiraan Cuaca &amp; Kualitas Udara Per Jam</span>
          <span style={{ fontWeight: 700, color: "#0F766E" }}>jamsejuk.id</span>
        </div>
      </div>
    ),
    {
      width: 1200,
      height: 630,
      headers: OG_CACHE_HEADERS,
    }
  );
}

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const citySlug = resolveCitySlug(searchParams.get("city"));
  const activity = resolveActivityMode(searchParams.get("activity"));
  const citySeed = V1_CITY_MAP[citySlug];
  const fallbackActivityLabel = ACTIVITY_LABELS[activity];

  try {
    const meta = await fetchShareMetaServer(citySlug, activity, 1500);
    if (!meta) {
      return renderStaticFallbackOgImage(
        citySeed.name,
        citySeed.tz_label,
        fallbackActivityLabel
      );
    }

    const isBesok = meta.horizon_mode === "besok";
    const horizonHeading = isBesok ? "REKOMENDASI BESOK" : "HARI INI";
    const status = meta.decision_status;

    const scoreBoxPalette =
      status === "ideal"
        ? {
            bg: "#DCFCE7",
            fg: "#15803D",
            border: "#86EFAC",
            topLabel: "SKOR NYAMAN",
            pillLabel: "Ideal",
          }
        : status === "compromise"
          ? {
              bg: "#FEF3C7",
              fg: "#B45309",
              border: "#FCD34D",
              topLabel: "SKOR NYAMAN",
              pillLabel: "Cukup Nyaman",
            }
          : {
              bg: "#E2E8F0",
              fg: "#334155",
              border: "#CBD5E1",
              topLabel: "MINIM RISIKO",
              pillLabel: "Kurang Ideal",
            };

    const leftHeadlineLabel =
      status === "ideal"
        ? "JAM PALING NYAMAN"
        : status === "compromise"
          ? "OPSI PALING LUMAYAN"
          : isBesok
            ? "TIDAK ADA JENDELA IDEAL BESOK"
            : "TIDAK ADA JENDELA IDEAL HARI INI";

    const footerLeftText =
      status === "no_ideal_window"
        ? `Catatan: ${meta.share_card.headline_reason}`
        : meta.share_card.avoid_summary
          ? `Hindari: ${meta.share_card.avoid_summary}`
          : "Kondisi jam aktif relatif stabil";

    return new ImageResponse(
      (
        <div
          style={{
            width: "1200px",
            height: "630px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            padding: "64px",
            backgroundColor: "#F4F8FA",
            color: "#0F172A",
            fontFamily: "sans-serif",
          }}
        >
          {/* Baris Atas: Identitas Merek & Pil Mode Aktivitas */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              borderBottom: "2px solid #CBD5E1",
              paddingBottom: "22px",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
              <div
                style={{
                  display: "flex",
                  backgroundColor: "#0F766E",
                  color: "#FFFFFF",
                  fontSize: "28px",
                  fontWeight: 800,
                  padding: "8px 22px",
                  borderRadius: "14px",
                }}
              >
                JamSejuk
              </div>
              <span
                style={{
                  fontSize: "23px",
                  color: "#475569",
                  fontWeight: 600,
                }}
              >
                Asisten Jam Keluar Rumah
              </span>
            </div>

            <div
              style={{
                display: "flex",
                backgroundColor: "#CCFBF1",
                color: "#0F766E",
                fontSize: "22px",
                fontWeight: 700,
                padding: "10px 22px",
                borderRadius: "999px",
              }}
            >
              {`Mode: ${meta.activity_label}`}
            </div>
          </div>

          {/* Area Inti Tengah (1072px lebar aman) */}
          <div
            style={{
              display: "flex",
              alignItems: "stretch",
              justifyContent: "space-between",
              gap: "32px",
              backgroundColor: "#FFFFFF",
              padding: "36px 40px",
              borderRadius: "28px",
              border: "2px solid #E2E8F0",
            }}
          >
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                justifyContent: "center",
                flex: 1,
                gap: "12px",
              }}
            >
              <span
                style={{
                  fontSize: "22px",
                  fontWeight: 800,
                  color: "#0F766E",
                  letterSpacing: "1px",
                }}
              >
                {`${meta.city_name.toUpperCase()} • ${horizonHeading}`}
              </span>

              {status === "no_ideal_window" ? (
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "10px",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      backgroundColor: "#FEE2E2",
                      color: "#B91C1C",
                      fontSize: "26px",
                      fontWeight: 800,
                      padding: "10px 18px",
                      borderRadius: "14px",
                    }}
                  >
                    {leftHeadlineLabel}
                  </div>
                  <span
                    style={{
                      fontSize: "22px",
                      color: "#475569",
                    }}
                  >
                    Sebaiknya pilih aktivitas di dalam ruang dulu. Jika terpaksa
                    keluar, jam paling minim risiko:
                  </span>
                  <span
                    style={{
                      fontSize: "42px",
                      fontWeight: 800,
                      color: "#0F172A",
                    }}
                  >
                    {meta.share_card.headline_window}
                  </span>
                </div>
              ) : (
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "10px",
                  }}
                >
                  <span
                    style={{
                      fontSize: "22px",
                      fontWeight: 700,
                      color: status === "ideal" ? "#15803D" : "#B45309",
                    }}
                  >
                    {leftHeadlineLabel}
                  </span>
                  <span
                    style={{
                      fontSize: "56px",
                      fontWeight: 800,
                      color: "#0F172A",
                      lineHeight: 1.05,
                    }}
                  >
                    {meta.share_card.headline_window}
                  </span>
                  <span
                    style={{
                      fontSize: "25px",
                      color: "#334155",
                      lineHeight: 1.35,
                    }}
                  >
                    {`"${meta.share_card.headline_reason}"`}
                  </span>
                </div>
              )}
            </div>

            {/* Kotak Skor Kanan */}
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                width: "260px",
                backgroundColor: scoreBoxPalette.bg,
                color: scoreBoxPalette.fg,
                border: `3px solid ${scoreBoxPalette.border}`,
                borderRadius: "24px",
                padding: "24px",
              }}
            >
              <span
                style={{
                  fontSize: "19px",
                  fontWeight: 800,
                  letterSpacing: "1px",
                }}
              >
                {scoreBoxPalette.topLabel}
              </span>
              <span
                style={{
                  fontSize: "84px",
                  fontWeight: 900,
                  lineHeight: 1.05,
                  marginTop: "6px",
                }}
              >
                {String(meta.share_card.headline_score)}
              </span>
              <span
                style={{
                  fontSize: "22px",
                  fontWeight: 700,
                  opacity: 0.85,
                }}
              >
                / 100
              </span>
              <div
                style={{
                  display: "flex",
                  marginTop: "12px",
                  backgroundColor: "#FFFFFF",
                  color: scoreBoxPalette.fg,
                  fontSize: "20px",
                  fontWeight: 800,
                  padding: "6px 18px",
                  borderRadius: "999px",
                }}
              >
                {scoreBoxPalette.pillLabel}
              </div>
            </div>
          </div>

          {/* Baris Kaki: Ringkasan Hindari, Lencana Sumber, & Domain */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              fontSize: "21px",
              color: "#475569",
              borderTop: "2px solid #CBD5E1",
              paddingTop: "18px",
            }}
          >
            <span style={{ fontWeight: 600, color: "#0F172A" }}>
              {footerLeftText}
            </span>
            <span>{`Sumber: ${meta.share_card.source_badge}`}</span>
            <span style={{ fontWeight: 800, color: "#0F766E" }}>
              jamsejuk.id
            </span>
          </div>
        </div>
      ),
      {
        width: 1200,
        height: 630,
        headers: OG_CACHE_HEADERS,
      }
    );
  } catch {
    return renderStaticFallbackOgImage(
      citySeed.name,
      citySeed.tz_label,
      fallbackActivityLabel
    );
  }
}
