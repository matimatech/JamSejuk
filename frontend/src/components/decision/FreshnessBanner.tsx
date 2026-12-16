// src/components/decision/FreshnessBanner.tsx
// Pita peringatan kuning saat usia data 120 - 360 menit (stale_warning / EC-03)

import { AlertTriangle } from "lucide-react";
import { UI_COPY } from "@/lib/copy";
import { computeStaleAgeHours } from "@/lib/format";
import type { FreshnessInfo } from "@/types/api";

interface FreshnessBannerProps {
  freshness: FreshnessInfo;
}

export function FreshnessBanner({ freshness }: FreshnessBannerProps) {
  if (freshness.status !== "stale_warning") {
    return null;
  }

  const ageHours = computeStaleAgeHours(freshness.age_minutes);

  return (
    <div
      role="status"
      className="mb-3 flex items-start gap-2.5 rounded-2xl border border-amber-300 bg-freshness-warn-bg p-3.5 text-xs leading-relaxed text-freshness-warn-fg shadow-sm"
    >
      <AlertTriangle
        className="mt-0.5 h-4 w-4 shrink-0 text-freshness-warn-fg"
        aria-hidden="true"
      />
      <p>
        {UI_COPY.sourceAndFreshness.staleWarningBanner(
          ageHours,
          freshness.updated_time_short
        )}
      </p>
    </div>
  );
}
