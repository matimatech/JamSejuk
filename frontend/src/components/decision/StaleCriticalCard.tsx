"use client";

// src/components/decision/StaleCriticalCard.tsx
// Layar perlindungan tenang saat usia data > 360 menit (stale_critical / EC-03)
// Menyembunyikan skor angka presisi dan daftar jam lama agar tidak menyesatkan pengguna.

import { Clock, RefreshCw } from "lucide-react";
import { UI_COPY } from "@/lib/copy";

interface StaleCriticalCardProps {
  updatedTimeShort?: string;
  isRefreshing: boolean;
  onRetry: () => void;
}

export function StaleCriticalCard({
  updatedTimeShort,
  isRefreshing,
  onRetry,
}: StaleCriticalCardProps) {
  return (
    <section
      role="alert"
      aria-live="polite"
      className="rounded-2xl border border-slate-300 bg-surface p-5 text-center shadow-sm"
    >
      <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-status-neutral-bg text-status-neutral-fg">
        <Clock className="h-5 w-5" aria-hidden="true" />
      </div>

      <h2 className="mt-3 text-base font-bold text-ink-primary">
        {UI_COPY.sourceAndFreshness.staleCritical.title}
      </h2>

      <p className="mt-2 text-xs leading-relaxed text-ink-muted">
        {UI_COPY.sourceAndFreshness.staleCritical.body}
      </p>

      {updatedTimeShort ? (
        <p className="mt-2 text-xs font-medium text-status-neutral-fg">
          Pembaruan terakhir: {updatedTimeShort}
        </p>
      ) : null}

      <button
        type="button"
        onClick={onRetry}
        disabled={isRefreshing}
        className="mt-4 inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-brand-primary px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-hover disabled:opacity-60"
      >
        <RefreshCw
          className={`h-4 w-4 ${isRefreshing ? "animate-spin" : ""}`}
          aria-hidden="true"
        />
        <span>{UI_COPY.sourceAndFreshness.staleCritical.button}</span>
      </button>
    </section>
  );
}
