// src/app/kota/[slug]/page.tsx
// Halaman publik Programmatic SEO 9 kota V1 (ISR revalidate = 900s, canonical bersih, JSON-LD)

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { CityInternalLinks } from "@/components/seo/CityInternalLinks";
import { CityJsonLd } from "@/components/seo/CityJsonLd";
import { DecisionWorkspace } from "@/components/workspace/DecisionWorkspace";
import {
  fetchCitiesServer,
  fetchRecommendationServer,
  fetchShareMetaServer,
} from "@/lib/api-client";
import {
  DEFAULT_ACTIVITY_MODE,
  isValidCitySlug,
  V1_CITIES,
  V1_CITY_MAP,
} from "@/lib/constants";
import { UI_COPY } from "@/lib/copy";
import {
  buildOfflineStaticCitySeo,
  getSiteBaseUrl,
} from "@/lib/share-formatter";

export const revalidate = 900;
export const dynamicParams = false;

export function generateStaticParams() {
  return V1_CITIES.map((city) => ({
    slug: city.slug,
  }));
}

interface CityPageProps {
  params: Promise<{ slug: string }>;
}

export async function generateMetadata({
  params,
}: CityPageProps): Promise<Metadata> {
  const { slug } = await params;
  if (!isValidCitySlug(slug)) {
    return {
      title: UI_COPY.errors.cityNotFound.title,
      description: UI_COPY.errors.cityNotFound.body,
    };
  }

  const siteBase = getSiteBaseUrl();
  const citySeed = V1_CITY_MAP[slug];
  const canonicalUrl = `${siteBase}/kota/${citySeed.slug}`;

  const shareMeta = await fetchShareMetaServer(slug, DEFAULT_ACTIVITY_MODE);
  const offlineFallback = buildOfflineStaticCitySeo(slug, DEFAULT_ACTIVITY_MODE);

  const title = shareMeta?.seo.title ?? offlineFallback.title;
  const description = shareMeta?.seo.description ?? offlineFallback.description;
  const ogImageUrl = shareMeta
    ? `${siteBase}${shareMeta.share_card.og_image_path}`
    : offlineFallback.ogImageUrl;

  return {
    title,
    description,
    alternates: {
      canonical: canonicalUrl,
    },
    openGraph: {
      type: "website",
      locale: "id_ID",
      siteName: UI_COPY.brandName,
      title,
      description,
      url: canonicalUrl,
      images: [
        {
          url: ogImageUrl,
          width: 1200,
          height: 630,
          type: "image/png",
          alt: `Jadwal jam paling nyaman di ${citySeed.name} versi JamSejuk`,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [ogImageUrl],
    },
  };
}

export default async function CityPage({ params }: CityPageProps) {
  const { slug } = await params;
  if (!isValidCitySlug(slug)) {
    notFound();
  }

  const citySeed = V1_CITY_MAP[slug];

  const [citiesPayload, initialRecommendation, initialShareMeta] =
    await Promise.all([
      fetchCitiesServer(900),
      fetchRecommendationServer(slug, DEFAULT_ACTIVITY_MODE, {
        revalidateSeconds: 900,
      }),
      fetchShareMetaServer(slug, DEFAULT_ACTIVITY_MODE),
    ]);

  const jsonLdTitle =
    initialShareMeta?.seo.title ??
    buildOfflineStaticCitySeo(slug, DEFAULT_ACTIVITY_MODE).title;

  return (
    <>
      <CityJsonLd
        city={citySeed}
        pageTitle={jsonLdTitle}
        updatedAtUtc={initialRecommendation?.freshness.updated_at_utc}
      />

      <DecisionWorkspace
        initialCities={citiesPayload.cities}
        initialCitySlug={slug}
        initialActivity={DEFAULT_ACTIVITY_MODE}
        initialRecommendation={initialRecommendation}
        initialShareMeta={initialShareMeta}
        routeMode="city_page"
      />

      <CityInternalLinks currentCitySlug={slug} />
    </>
  );
}
