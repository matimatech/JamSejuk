// src/components/decision/HorizonBadge.tsx
// Lencana horison waktu "Hari Ini" (< 21:00 lokal) vs "Rekomendasi Besok" (>= 21:00 lokal / EC-04)

import { CalendarClock, Sun } from "lucide-react";
import { UI_COPY } from "@/lib/copy";
import { formatTargetDateLocal } from "@/lib/format";
import type { CitySummary, HorizonInfo } from "@/types/api";

interface HorizonBadgeProps {
  city: CitySummary;
  horizon: HorizonInfo;
}

export function HorizonBadge({ city, horizon }: HorizonBadgeProps) {
  const isBesok = horizon.mode === "besok";
  const formattedDate = formatTargetDateLocal(horizon.target_date_local);

  return (
    <div
      className={`mb-3 rounded-2xl border p-3.5 ${
        isBesok
          ? "border-brand-primary/30 bg-brand-soft/60"
          : "border-slate-200 bg-surface"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold ${
            isBesok
              ? "bg-brand-primary text-white"
              : "bg-brand-soft text-brand-primary"
          }`}
        >
          {isBesok ? (
            <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <Sun className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>
            {isBesok
              ? UI_COPY.horizon.besok.badge
              : UI_COPY.horizon.hari_ini.badge}
          </span>
        </span>

        <span className="text-xs font-semibold text-ink-muted">
          {formattedDate} · {city.tz_label}
        </span>
      </div>

      <h1 className="mt-2 text-base font-bold text-ink-primary">
        {isBesok
          ? UI_COPY.horizon.besok.title(city.name)
          : `${UI_COPY.horizon.hari_ini.title} (${city.name})`}
      </h1>

      <p className="mt-0.5 text-xs leading-relaxed text-ink-muted">
        {isBesok
          ? UI_COPY.horizon.besok.subtitle(city.name, city.tz_label)
          : UI_COPY.horizon.hari_ini.subtitle(city.tz_label)}
      </p>
    </div>
  );
}
