// src/components/seo/CityInternalLinks.tsx
// Navigasi internal antar 9 halaman publik kota V1 untuk Programmatic SEO

import Link from "next/link";
import { V1_CITIES } from "@/lib/constants";
import { UI_COPY } from "@/lib/copy";
import type { CitySlug } from "@/types/api";

interface CityInternalLinksProps {
  currentCitySlug?: CitySlug;
}

export function CityInternalLinks({ currentCitySlug }: CityInternalLinksProps) {
  return (
    <footer className="mt-6 rounded-2xl border border-slate-200 bg-surface p-4 shadow-sm">
      <h2 className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
        Jadwal Cuaca &amp; Kualitas Udara 9 Kota Indonesia
      </h2>
      <nav
        aria-label="Halaman kota JamSejuk"
        className="mt-2.5 flex flex-wrap gap-2"
      >
        {V1_CITIES.map((city) => {
          const isCurrent = city.slug === currentCitySlug;
          return (
            <Link
              key={city.slug}
              href={`/kota/${city.slug}`}
              aria-current={isCurrent ? "page" : undefined}
              className={`inline-flex min-h-[44px] items-center rounded-xl px-3 py-2 text-xs font-medium transition-colors ${
                isCurrent
                  ? "bg-brand-soft text-brand-primary ring-1 ring-brand-primary/30"
                  : "bg-slate-100 text-ink-primary hover:bg-slate-200"
              }`}
            >
              <span>{city.name}</span>
              <span className="ml-1 text-[11px] text-ink-muted">
                ({city.tz_label})
              </span>
            </Link>
          );
        })}
      </nav>
      <p className="mt-3 text-xs leading-relaxed text-ink-muted">
        {UI_COPY.privacyNote}
      </p>
    </footer>
  );
}
