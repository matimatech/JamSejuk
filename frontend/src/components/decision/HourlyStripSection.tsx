// src/components/decision/HourlyStripSection.tsx
// Deretan perbandingan skor per jam menggunakan Flexbox ringan tanpa pustaka grafik kanvas (FR-07)

import { UI_COPY } from "@/lib/copy";
import { getScoreToneClasses } from "@/lib/format";
import type { HourlyStripItem, TimezoneLabel } from "@/types/api";

interface HourlyStripSectionProps {
  hourlyStrip: HourlyStripItem[];
  tzLabel: TimezoneLabel;
}

export function HourlyStripSection({
  hourlyStrip,
  tzLabel,
}: HourlyStripSectionProps) {
  if (!hourlyStrip || hourlyStrip.length === 0) {
    return null;
  }

  return (
    <section
      aria-label={UI_COPY.hourlyStrip.title(tzLabel)}
      className="mt-4 rounded-2xl border border-slate-200 bg-surface p-4 shadow-sm"
    >
      <h2 className="text-sm font-bold text-ink-primary">
        {UI_COPY.hourlyStrip.title(tzLabel)}
      </h2>

      <div className="mt-3 flex gap-2 overflow-x-auto pb-2">
        {hourlyStrip.map((slot) => {
          const tone = getScoreToneClasses(
            slot.comfort_score,
            slot.is_safety_capped
          );
          return (
            <div
              key={slot.hour_slot_utc}
              className={`flex min-w-[76px] shrink-0 flex-col items-center rounded-xl border bg-slate-50/70 p-2.5 text-center ${tone.border}`}
            >
              <span className="text-xs font-bold text-ink-primary">
                {slot.hour_local}
              </span>

              <span
                className={`mt-1.5 inline-flex min-w-[44px] items-center justify-center rounded-lg px-2 py-1 text-sm font-extrabold ${tone.badgeBg} ${tone.badgeFg}`}
              >
                {slot.comfort_score}
              </span>

              <span className="mt-1.5 text-[11px] text-ink-muted">
                {slot.apparent_temp_c}°C
              </span>
              <span className="text-[11px] text-ink-muted">
                Hujan {slot.rain_prob_pct}%
              </span>
            </div>
          );
        })}
      </div>

      <p className="mt-1 text-xs text-ink-muted">
        {UI_COPY.hourlyStrip.footerNote}
      </p>
    </section>
  );
}
