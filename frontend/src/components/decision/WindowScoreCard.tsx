// src/components/decision/WindowScoreCard.tsx
// Kartu Jendela Terbaik #1 & #2 lengkap dengan metrik ringkas dan tooltip 1 kalimat

import { CloudRain, SunMedium, Thermometer, Wind } from "lucide-react";
import { MetricTooltip } from "@/components/actions/MetricTooltip";
import { UI_COPY } from "@/lib/copy";
import { formatLocalWindowRange } from "@/lib/format";
import type {
  BestWindowItem,
  DecisionStatus,
  TimezoneLabel,
} from "@/types/api";

interface WindowScoreCardProps {
  windowItem: BestWindowItem;
  tzLabel: TimezoneLabel;
  decisionStatus: Exclude<DecisionStatus, "no_ideal_window">;
}

export function WindowScoreCard({
  windowItem,
  tzLabel,
  decisionStatus,
}: WindowScoreCardProps) {
  const isPrimary = windowItem.rank === 1;
  const isIdeal =
    decisionStatus === "ideal" && windowItem.comfort_score >= 75;

  const cardLabel = isPrimary
    ? decisionStatus === "ideal"
      ? UI_COPY.decision.ideal.primaryCardTitle
      : UI_COPY.decision.compromise.primaryCardTitle
    : decisionStatus === "ideal"
      ? UI_COPY.decision.ideal.secondaryCardTitle
      : UI_COPY.decision.compromise.secondaryCardTitle;

  const badgeText = isIdeal
    ? UI_COPY.decision.ideal.statusBadge
    : UI_COPY.decision.compromise.statusBadge;

  const badgeTone = isIdeal
    ? "bg-status-ideal-bg text-status-ideal-fg border-emerald-200"
    : "bg-status-compromise-bg text-status-compromise-fg border-amber-200";

  const cardBorderTone = isPrimary
    ? isIdeal
      ? "border-emerald-300 ring-1 ring-emerald-500/15"
      : "border-amber-300 ring-1 ring-amber-500/15"
    : "border-slate-200";

  return (
    <article
      className={`rounded-2xl border bg-surface p-4 shadow-sm ${cardBorderTone}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <span className="text-xs font-bold uppercase tracking-wide text-brand-primary">
            #{windowItem.rank} · {cardLabel}
          </span>
          <p
            className={`mt-1 font-extrabold tracking-tight text-ink-primary ${
              isPrimary ? "text-2xl" : "text-xl"
            }`}
          >
            {formatLocalWindowRange(
              windowItem.start_local,
              windowItem.end_local,
              tzLabel
            )}
          </p>
        </div>

        <div className="flex items-center">
          <div
            className={`rounded-xl border px-3 py-1.5 text-right ${badgeTone}`}
          >
            <div className="text-lg font-extrabold leading-none">
              {windowItem.comfort_score}
              <span className="text-xs font-semibold opacity-80">/100</span>
            </div>
            <div className="mt-0.5 text-[11px] font-semibold">{badgeText}</div>
          </div>
          {isPrimary ? (
            <MetricTooltip copyKey="tooltip_comfort_score" />
          ) : null}
        </div>
      </div>

      <p className="mt-2.5 text-sm font-medium leading-relaxed text-ink-primary">
        {windowItem.reason_text}
      </p>

      {isPrimary ? (
        <div className="mt-3 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 text-xs text-ink-primary sm:grid-cols-3">
          <div className="flex items-center justify-between rounded-xl bg-slate-50 pl-2.5 pr-1">
            <span className="inline-flex items-center gap-1.5">
              <Thermometer
                className="h-3.5 w-3.5 text-brand-primary"
                aria-hidden="true"
              />
              <span>
                Terasa <strong>{windowItem.metrics.apparent_temp_c}°C</strong>
              </span>
            </span>
            <MetricTooltip copyKey="tooltip_apparent_temp" />
          </div>

          <div className="flex items-center justify-between rounded-xl bg-slate-50 pl-2.5 pr-1">
            <span>
              US AQI <strong>{windowItem.metrics.us_aqi}</strong>
            </span>
            <MetricTooltip copyKey="tooltip_us_aqi" />
          </div>

          <div className="flex items-center justify-between rounded-xl bg-slate-50 pl-2.5 pr-1">
            <span>
              PM2.5 <strong>{windowItem.metrics.pm25_ugm3}</strong>
            </span>
            <MetricTooltip copyKey="tooltip_pm25" />
          </div>

          <div className="flex items-center justify-between rounded-xl bg-slate-50 pl-2.5 pr-1">
            <span className="inline-flex items-center gap-1.5">
              <CloudRain
                className="h-3.5 w-3.5 text-brand-primary"
                aria-hidden="true"
              />
              <span>
                Hujan <strong>{windowItem.metrics.rain_prob_pct}%</strong>
              </span>
            </span>
            <MetricTooltip copyKey="tooltip_rain_prob" />
          </div>

          <div className="flex items-center justify-between rounded-xl bg-slate-50 pl-2.5 pr-1">
            <span className="inline-flex items-center gap-1.5">
              <SunMedium
                className="h-3.5 w-3.5 text-amber-600"
                aria-hidden="true"
              />
              <span>
                UV <strong>{windowItem.metrics.uv_index}</strong>
              </span>
            </span>
            <MetricTooltip copyKey="tooltip_uv_index" />
          </div>

          <div className="flex min-h-[44px] items-center rounded-xl bg-slate-50 px-2.5">
            <span className="inline-flex items-center gap-1.5">
              <Wind
                className="h-3.5 w-3.5 text-ink-muted"
                aria-hidden="true"
              />
              <span>
                Angin <strong>{windowItem.metrics.wind_kmh} km/j</strong>
              </span>
            </span>
          </div>
        </div>
      ) : null}
    </article>
  );
}
