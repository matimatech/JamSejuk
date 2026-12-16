// src/components/decision/LeastRiskCard.tsx
// Subkartu "Jam Paling Minim Risiko (Jika Terpaksa Keluar)" saat hari buruk seharian (no_ideal_window / EC-01)

import { MetricTooltip } from "@/components/actions/MetricTooltip";
import { UI_COPY } from "@/lib/copy";
import { formatLocalWindowRange } from "@/lib/format";
import type { LeastRiskWindowItem, TimezoneLabel } from "@/types/api";

interface LeastRiskCardProps {
  leastRiskWindow: LeastRiskWindowItem;
  tzLabel: TimezoneLabel;
}

export function LeastRiskCard({
  leastRiskWindow,
  tzLabel,
}: LeastRiskCardProps) {
  return (
    <article className="mt-3 rounded-2xl border border-slate-300 bg-status-neutral-bg/50 p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-xs font-bold uppercase tracking-wide text-status-neutral-fg">
            {UI_COPY.decision.noIdealWindow.leastRiskTitle}
          </h3>
          <p className="mt-1 text-xl font-extrabold text-ink-primary">
            {formatLocalWindowRange(
              leastRiskWindow.start_local,
              leastRiskWindow.end_local,
              tzLabel
            )}
          </p>
        </div>

        <div className="flex items-center">
          <div className="rounded-xl border border-slate-300 bg-status-neutral-bg px-3 py-1.5 text-right text-status-neutral-fg">
            <div className="text-base font-extrabold leading-none">
              {leastRiskWindow.comfort_score}
              <span className="text-xs font-semibold opacity-80">/100</span>
            </div>
            <div className="mt-0.5 text-[11px] font-semibold">
              {UI_COPY.decision.noIdealWindow.leastRiskBadge}
            </div>
          </div>
          <MetricTooltip copyKey="tooltip_comfort_score" />
        </div>
      </div>

      <p className="mt-1.5 text-xs text-ink-muted">
        {UI_COPY.decision.noIdealWindow.leastRiskSubtitle}
      </p>

      <p className="mt-2 text-sm font-medium text-ink-primary">
        {leastRiskWindow.reason_text}
      </p>

      <div className="mt-3 flex flex-wrap gap-2 text-xs text-status-neutral-fg">
        <span className="rounded-lg bg-white px-2.5 py-1">
          Terasa <strong>{leastRiskWindow.metrics.apparent_temp_c}°C</strong>
        </span>
        <span className="rounded-lg bg-white px-2.5 py-1">
          US AQI <strong>{leastRiskWindow.metrics.us_aqi}</strong>
        </span>
        <span className="rounded-lg bg-white px-2.5 py-1">
          Hujan <strong>{leastRiskWindow.metrics.rain_prob_pct}%</strong>
        </span>
      </div>
    </article>
  );
}
