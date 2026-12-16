// src/components/decision/HeroDecisionCard.tsx
// Pembungkus kartu keputusan utama: ideal, compromise, atau no_ideal_window (FR-02 & EC-01)

import { Home } from "lucide-react";
import { AvoidWindowsBox } from "@/components/decision/AvoidWindowsBox";
import { DataSourceBadge } from "@/components/decision/DataSourceBadge";
import { HorizonBadge } from "@/components/decision/HorizonBadge";
import { LeastRiskCard } from "@/components/decision/LeastRiskCard";
import { WindowScoreCard } from "@/components/decision/WindowScoreCard";
import { UI_COPY } from "@/lib/copy";
import type { RecommendationResponse } from "@/types/api";

interface HeroDecisionCardProps {
  recommendation: RecommendationResponse;
}

export function HeroDecisionCard({ recommendation }: HeroDecisionCardProps) {
  const {
    city,
    horizon,
    freshness,
    data_source,
    decision_status,
    best_windows,
    least_risk_window,
    avoid_windows,
  } = recommendation;

  return (
    <section aria-label="Rekomendasi jam aktivitas luar ruang">
      <HorizonBadge city={city} horizon={horizon} />

      {decision_status === "no_ideal_window" ? (
        <div>
          <article
            role="status"
            className="rounded-2xl border border-red-200 bg-status-caution-bg p-4 shadow-sm"
          >
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white text-status-caution-fg">
                <Home className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-base font-extrabold text-status-caution-fg">
                  {UI_COPY.decision.noIdealWindow.title(horizon.mode)}
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-ink-primary">
                  {UI_COPY.decision.noIdealWindow.indoorAdvice(city.name)}
                </p>
              </div>
            </div>
          </article>

          {least_risk_window ? (
            <LeastRiskCard
              leastRiskWindow={least_risk_window}
              tzLabel={city.tz_label}
            />
          ) : null}
        </div>
      ) : (
        <div>
          {decision_status === "compromise" ? (
            <p className="mb-3 rounded-xl border border-amber-200 bg-status-compromise-bg px-3.5 py-2.5 text-xs font-medium leading-relaxed text-status-compromise-fg">
              {UI_COPY.decision.compromise.note}
            </p>
          ) : null}

          <div className="space-y-3">
            {best_windows.map((win) => (
              <WindowScoreCard
                key={`${win.rank}-${win.hour_slot_utc}`}
                windowItem={win}
                tzLabel={city.tz_label}
                decisionStatus={decision_status}
              />
            ))}
          </div>

          <AvoidWindowsBox
            avoidWindows={avoid_windows}
            tzLabel={city.tz_label}
          />
        </div>
      )}

      <DataSourceBadge dataSource={data_source} freshness={freshness} />
    </section>
  );
}
