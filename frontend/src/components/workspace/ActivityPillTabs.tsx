"use client";

// src/components/workspace/ActivityPillTabs.tsx
// Tiga tombol pil mode aktivitas baku dengan area sentuh >= 44x44px (FR-01)

import { Bike, Footprints, Users } from "lucide-react";
import { VALID_ACTIVITY_MODES } from "@/lib/constants";
import { ACTIVITY_LABELS } from "@/lib/copy";
import type { ActivityMode } from "@/types/api";

interface ActivityPillTabsProps {
  selectedActivity: ActivityMode;
  onSelectActivity: (activity: ActivityMode) => void;
}

export function ActivityPillTabs({
  selectedActivity,
  onSelectActivity,
}: ActivityPillTabsProps) {
  function renderIcon(mode: ActivityMode) {
    if (mode === "olahraga_lari") {
      return <Footprints className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    }
    if (mode === "komuter_motor") {
      return <Bike className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
    }
    return <Users className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
  }

  return (
    <div
      role="group"
      aria-label="Pilih mode aktivitas luar ruang"
      className="mt-3 grid grid-cols-3 gap-1.5 rounded-2xl bg-slate-100 p-1"
    >
      {VALID_ACTIVITY_MODES.map((mode) => {
        const isActive = mode === selectedActivity;
        return (
          <button
            key={mode}
            type="button"
            aria-pressed={isActive}
            onClick={() => onSelectActivity(mode)}
            className={`inline-flex min-h-[44px] flex-col items-center justify-center gap-0.5 rounded-xl px-2 py-1.5 text-center text-[11px] font-bold leading-tight transition-all sm:flex-row sm:gap-1.5 sm:text-xs ${
              isActive
                ? "bg-brand-primary text-white shadow-sm"
                : "text-ink-muted hover:bg-white/70 hover:text-ink-primary"
            }`}
          >
            {renderIcon(mode)}
            <span>{ACTIVITY_LABELS[mode]}</span>
          </button>
        );
      })}
    </div>
  );
}
