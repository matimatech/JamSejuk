// src/app/not-found.tsx
// Halaman 404 ramah ketika pengguna membuka slug kota di luar 9 kota V1

import Link from "next/link";
import { MapPinOff } from "lucide-react";
import { CityInternalLinks } from "@/components/seo/CityInternalLinks";
import { UI_COPY } from "@/lib/copy";

export default function NotFoundPage() {
  return (
    <div className="pt-4">
      <section className="rounded-2xl border border-slate-200 bg-surface p-6 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-brand-soft text-brand-primary">
          <MapPinOff className="h-6 w-6" aria-hidden="true" />
        </div>

        <h1 className="mt-3 text-lg font-extrabold text-ink-primary">
          {UI_COPY.errors.cityNotFound.title}
        </h1>

        <p className="mt-2 text-xs leading-relaxed text-ink-muted">
          {UI_COPY.errors.cityNotFound.body}
        </p>

        <Link
          href="/kota/jakarta"
          className="mt-4 inline-flex min-h-[44px] items-center justify-center rounded-xl bg-brand-primary px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-hover"
        >
          {UI_COPY.errors.cityNotFound.button}
        </Link>
      </section>

      <CityInternalLinks />
    </div>
  );
}
