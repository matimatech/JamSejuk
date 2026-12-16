"use client";

// src/components/actions/ShareScheduleButton.tsx
// Tombol Bagikan ke WhatsApp (Web Share API sinkron + fallback wa.me + Salin Teks Jadwal)

import { useState } from "react";
import { Check, Copy, Share2 } from "lucide-react";
import { UI_COPY } from "@/lib/copy";
import { buildFallbackShareMetaFromRecommendation } from "@/lib/share-formatter";
import type { RecommendationResponse, ShareMetaResponse } from "@/types/api";

interface ShareScheduleButtonProps {
  recommendation: RecommendationResponse;
  shareMeta: ShareMetaResponse | null;
}

export function ShareScheduleButton({
  recommendation,
  shareMeta,
}: ShareScheduleButtonProps) {
  const [copied, setCopied] = useState(false);

  const activeShare =
    shareMeta ?? buildFallbackShareMetaFromRecommendation(recommendation);
  const whatsappText = activeShare.share_card.whatsapp_text;

  async function handlePrimaryShare() {
    if (
      typeof navigator !== "undefined" &&
      typeof navigator.share === "function"
    ) {
      try {
        await navigator.share({
          title: activeShare.seo.title,
          text: whatsappText,
        });
        return;
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") {
          return;
        }
        // Lanjut ke fallback wa.me jika Web Share API ditolak browser desktop
      }
    }

    const waUrl = `https://wa.me/?text=${encodeURIComponent(whatsappText)}`;
    if (typeof window !== "undefined") {
      window.open(waUrl, "_blank", "noopener,noreferrer");
    }
  }

  async function handleCopyText() {
    if (typeof navigator === "undefined" || !navigator.clipboard) {
      return;
    }
    try {
      await navigator.clipboard.writeText(whatsappText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      // Abaikan bila izin clipboard dibatasi
    }
  }

  return (
    <section
      aria-label="Bagikan jadwal keluar rumah"
      className="mt-4 rounded-2xl border border-slate-200 bg-surface p-3.5 shadow-sm"
    >
      <div className="flex flex-col gap-2 sm:flex-row">
        <button
          type="button"
          onClick={handlePrimaryShare}
          className="inline-flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-xl bg-brand-primary px-4 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-hover focus:outline-none focus:ring-2 focus:ring-brand-primary/40"
        >
          <Share2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{UI_COPY.share.whatsappButton}</span>
        </button>

        <button
          type="button"
          onClick={handleCopyText}
          className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-medium text-ink-primary transition-colors hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-brand-primary/30"
        >
          {copied ? (
            <Check
              className="h-4 w-4 shrink-0 text-status-ideal-fg"
              aria-hidden="true"
            />
          ) : (
            <Copy className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
          )}
          <span>{UI_COPY.share.copyButton}</span>
        </button>
      </div>

      {copied ? (
        <p
          role="status"
          className="mt-2 text-center text-xs font-medium text-status-ideal-fg"
        >
          {UI_COPY.share.copiedConfirmation}
        </p>
      ) : null}
    </section>
  );
}
