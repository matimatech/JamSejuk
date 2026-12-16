// src/components/decision/AvoidWindowsBox.tsx
// Blok rentang jam yang sebaiknya dihindari pada hari aktif

import { ShieldAlert } from "lucide-react";
import { UI_COPY } from "@/lib/copy";
import { formatLocalWindowRange } from "@/lib/format";
import type { AvoidWindowItem, TimezoneLabel } from "@/types/api";

interface AvoidWindowsBoxProps {
  avoidWindows: AvoidWindowItem[];
  tzLabel: TimezoneLabel;
}

export function AvoidWindowsBox({
  avoidWindows,
  tzLabel,
}: AvoidWindowsBoxProps) {
  if (avoidWindows.length === 0) {
    return (
      <div className="mt-3 rounded-2xl border border-slate-200 bg-surface p-3.5 text-xs text-ink-muted">
        {UI_COPY.decision.avoidEmpty}
      </div>
    );
  }

  return (
    <section
      aria-label={UI_COPY.decision.avoidTitle}
      className="mt-3 rounded-2xl border border-red-200 bg-status-caution-bg p-3.5"
    >
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-status-caution-fg">
        <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
        <h2>{UI_COPY.decision.avoidTitle}</h2>
      </div>

      <ul className="mt-2 space-y-2">
        {avoidWindows.map((item) => (
          <li
            key={`${item.start_local}-${item.end_local}`}
            className="rounded-xl bg-white/80 p-2.5 text-xs"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-bold text-status-caution-fg">
                {formatLocalWindowRange(
                  item.start_local,
                  item.end_local,
                  tzLabel
                )}
              </span>
              <span className="rounded-md bg-status-caution-bg px-2 py-0.5 text-[11px] font-semibold text-status-caution-fg">
                Skor terendah {item.worst_score}/100
              </span>
            </div>
            <p className="mt-1 leading-relaxed text-ink-primary">
              {item.reason_text}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
