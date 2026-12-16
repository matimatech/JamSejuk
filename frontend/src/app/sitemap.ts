// src/app/sitemap.ts
// Peta situs Programmatic SEO untuk beranda "/" + 9 halaman kota "/kota/{slug}" (ISR 900s)

import type { MetadataRoute } from "next";
import { fetchCitiesServer } from "@/lib/api-client";
import { V1_CITIES } from "@/lib/constants";
import { getSiteBaseUrl } from "@/lib/share-formatter";

export const revalidate = 900;

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const siteBase = getSiteBaseUrl();
  const citiesPayload = await fetchCitiesServer(900);
  const lastMod = citiesPayload.updated_at_utc
    ? new Date(citiesPayload.updated_at_utc)
    : new Date("2026-12-16T00:00:00Z");

  const entries: MetadataRoute.Sitemap = [
    {
      url: `${siteBase}/`,
      lastModified: lastMod,
      changeFrequency: "hourly",
      priority: 1.0,
    },
  ];

  for (const city of V1_CITIES) {
    entries.push({
      url: `${siteBase}/kota/${city.slug}`,
      lastModified: lastMod,
      changeFrequency: "hourly",
      priority: 0.9,
    });
  }

  return entries;
}
