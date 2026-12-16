"use client";

// src/components/workspace/CitySelectorSheet.tsx
// Pemilih 9 kota V1 lintas WIB/WITA/WIT dengan area sentuh >= 44x44px (FR-01)

import { useEffect, useId, useRef, useState } from "react";
import { Check, ChevronDown, MapPin } from "lucide-react";
import { UI_COPY } from "@/lib/copy";
import type { CityListItem, CitySlug } from "@/types/api";

interface CitySelectorSheetProps {
  cities: CityListItem[];
  selectedCitySlug: CitySlug;
  onSelectCity: (citySlug: CitySlug) => void;
}

export function CitySelectorSheet({
  cities,
  selectedCitySlug,
  onSelectCity,
}: CitySelectorSheetProps) {
  const [open, setOpen] = useState(false);
  const listboxId = useId();
  const containerRef = useRef<HTMLDivElement | null>(null);

  const activeCity =
    cities.find((c) => c.slug === selectedCitySlug) ?? cities[0];

  useEffect(() => {
    if (!open) {
      return;
    }
    function handleOutside(event: MouseEvent | TouchEvent) {
      if (
        containerRef.current &&
        event.target instanceof Node &&
        !containerRef.current.contains(event.target)
      ) {
        setOpen(false);
      }
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("touchstart", handleOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("touchstart", handleOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-label={`${UI_COPY.citySelectorLabel}: ${activeCity?.name ?? selectedCitySlug}`}
        aria-expanded={open}
        aria-controls={listboxId}
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-ink-primary shadow-sm transition-colors hover:border-brand-primary/40 hover:bg-brand-soft/40 focus:outline-none focus:ring-2 focus:ring-brand-primary/40"
      >
        <MapPin
          className="h-3.5 w-3.5 shrink-0 text-brand-primary"
          aria-hidden="true"
        />
        <span>{activeCity?.name ?? selectedCitySlug}</span>
        <span className="rounded-md bg-brand-soft px-1.5 py-0.5 text-[10px] font-extrabold text-brand-primary">
          {activeCity?.tz_label ?? "WIB"}
        </span>
        <ChevronDown
          className={`h-3.5 w-3.5 shrink-0 text-ink-muted transition-transform ${
            open ? "rotate-180" : ""
          }`}
          aria-hidden="true"
        />
      </button>

      {open ? (
        <div
          id={listboxId}
          role="listbox"
          aria-label={UI_COPY.citySelectorLabel}
          className="absolute right-0 z-40 mt-2 w-64 rounded-2xl border border-slate-200 bg-surface p-2 shadow-xl"
        >
          <p className="px-2.5 py-1.5 text-[11px] font-bold uppercase tracking-wide text-ink-muted">
            {UI_COPY.citySelectorLabel} (9 Kota V1)
          </p>
          <div className="max-h-72 space-y-1 overflow-y-auto">
            {cities.map((city) => {
              const isSelected = city.slug === selectedCitySlug;
              return (
                <button
                  key={city.slug}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  onClick={() => {
                    onSelectCity(city.slug);
                    setOpen(false);
                  }}
                  className={`flex min-h-[44px] w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs transition-colors ${
                    isSelected
                      ? "bg-brand-soft font-bold text-brand-primary"
                      : "font-medium text-ink-primary hover:bg-slate-100"
                  }`}
                >
                  <div>
                    <span className="block text-sm">{city.name}</span>
                    <span className="block text-[11px] font-normal text-ink-muted">
                      {city.province}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-ink-muted">
                      {city.tz_label}
                    </span>
                    {isSelected ? (
                      <Check
                        className="h-4 w-4 text-brand-primary"
                        aria-hidden="true"
                      />
                    ) : null}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}
