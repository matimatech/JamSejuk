"use client";

// src/components/workspace/TopContextBar.tsx
// Baris atas identitas merek JamSejuk, pemilih kota, dan 3 pil mode aktivitas

import Link from "next/link";
import { Wind } from "lucide-react";
import { ActivityPillTabs } from "@/components/workspace/ActivityPillTabs";
import { CitySelectorSheet } from "@/components/workspace/CitySelectorSheet";
import { ACTIVITY_TAGLINES, UI_COPY } from "@/lib/copy";
import type { ActivityMode, CityListItem, CitySlug } from "@/types/api";

interface TopContextBarProps {
  cities: CityListItem[];
  selectedCitySlug: CitySlug;
  selectedActivity: ActivityMode;
  onSelectCity: (citySlug: CitySlug) => void;
  onSelectActivity: (activity: ActivityMode) => void;
}

export function TopContextBar({
  cities,
  selectedCitySlug,
  selectedActivity,
  onSelectCity,
  onSelectActivity,
}: TopContextBarProps) {
  return (
    <header className="mb-4 rounded-2xl border border-slate-200 bg-surface p-3.5 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <Link
          href="/"
          className="inline-flex min-h-[44px] items-center gap-2 rounded-xl pr-2 focus:outline-none focus:ring-2 focus:ring-brand-primary/40"
        >
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-primary text-white shadow-sm">
            <Wind className="h-5 w-5" aria-hidden="true" />
          </span>
          <span>
            <span className="block text-base font-extrabold tracking-tight text-brand-primary">
              {UI_COPY.brandName}
            </span>
            <span className="block text-[11px] leading-tight text-ink-muted">
              {UI_COPY.brandSlogan}
            </span>
          </span>
        </Link>

        <CitySelectorSheet
          cities={cities}
          selectedCitySlug={selectedCitySlug}
          onSelectCity={onSelectCity}
        />
      </div>

      <ActivityPillTabs
        selectedActivity={selectedActivity}
        onSelectActivity={onSelectActivity}
      />

      <p className="mt-2 text-center text-[11px] text-ink-muted">
        {ACTIVITY_TAGLINES[selectedActivity]}
      </p>
    </header>
  );
}
