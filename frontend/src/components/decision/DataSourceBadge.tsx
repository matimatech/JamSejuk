// src/components/decision/DataSourceBadge.tsx
// Lencana kejujuran sumber data (sensor_fisik OpenAQ vs estimasi_model Open-Meteo / FR-03 & EC-02)

import { CloudCog, Radio } from "lucide-react";
import { MetricTooltip } from "@/components/actions/MetricTooltip";
import { UI_COPY } from "@/lib/copy";
import type { DataSourceInfo, FreshnessInfo } from "@/types/api";

interface DataSourceBadgeProps {
  dataSource: DataSourceInfo;
  freshness: FreshnessInfo;
}

export function DataSourceBadge({
  dataSource,
  freshness,
}: DataSourceBadgeProps) {
  const isSensorFisik =
    dataSource.type === "sensor_fisik" && !dataSource.fallback_active;

  const primaryText = isSensorFisik
    ? UI_COPY.sourceAndFreshness.sensorFisikLabel(freshness.updated_time_short)
    : UI_COPY.sourceAndFreshness.estimasiModelLabel;

  return (
    <div className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-ink-muted">
      <div className="flex items-start gap-2">
        {isSensorFisik ? (
          <Radio
            className="mt-0.5 h-4 w-4 shrink-0 text-status-ideal-fg"
            aria-hidden="true"
          />
        ) : (
          <CloudCog
            className="mt-0.5 h-4 w-4 shrink-0 text-status-neutral-fg"
            aria-hidden="true"
          />
        )}
        <div className="leading-snug">
          <p className="font-medium text-ink-primary">{primaryText}</p>
          <p className="mt-0.5 text-[11px] text-ink-muted">
            {dataSource.badge_text} ·{" "}
            {UI_COPY.sourceAndFreshness.freshSubInfo(
              freshness.updated_time_short
            )}
          </p>
        </div>
      </div>

      <MetricTooltip
        copyKey={
          isSensorFisik ? "badge_sensor_fisik" : "badge_estimasi_model"
        }
      />
    </div>
  );
}
