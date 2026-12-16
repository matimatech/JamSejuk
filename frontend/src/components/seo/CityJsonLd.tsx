// src/components/seo/CityJsonLd.tsx
// Skema JSON-LD WebPage + BreadcrumbList + City (tanpa LocalBusiness / HVACBusiness)
// Mengacu 1:1 pada docs/growth/BRAND_AND_SEO_SPEC.md Bab 2.5

import { getSiteBaseUrl } from "@/lib/share-formatter";
import type { StaticCitySeed } from "@/lib/constants";

interface CityJsonLdProps {
  city: StaticCitySeed;
  pageTitle: string;
  updatedAtUtc?: string;
}

export function CityJsonLd({
  city,
  pageTitle,
  updatedAtUtc,
}: CityJsonLdProps) {
  const siteBase = getSiteBaseUrl();
  const cityUrl = `${siteBase}/kota/${city.slug}`;

  const schemaGraph = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "WebPage",
        "@id": `${cityUrl}#webpage`,
        url: cityUrl,
        name: pageTitle,
        description: `Rekomendasi jam paling nyaman beraktivitas di luar ruang untuk wilayah ${city.name} berdasarkan prakiraan cuaca dan kualitas udara per jam.`,
        inLanguage: "id-ID",
        isPartOf: {
          "@type": "WebApplication",
          name: "JamSejuk",
          url: siteBase,
          applicationCategory: "WeatherApplication",
          operatingSystem: "Web",
        },
        about: {
          "@type": "City",
          name: city.name,
          containedInPlace: {
            "@type": "AdministrativeArea",
            name: `${city.province}, Indonesia`,
          },
        },
        ...(updatedAtUtc ? { dateModified: updatedAtUtc } : {}),
      },
      {
        "@type": "BreadcrumbList",
        itemListElement: [
          {
            "@type": "ListItem",
            position: 1,
            name: "Beranda JamSejuk",
            item: `${siteBase}/`,
          },
          {
            "@type": "ListItem",
            position: 2,
            name: city.name,
            item: cityUrl,
          },
        ],
      },
    ],
  };

  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(schemaGraph) }}
    />
  );
}
