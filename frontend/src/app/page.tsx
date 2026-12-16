// src/app/page.tsx
// Beranda utama SSR: membaca cookie jamsejuk_city & jamsejuk_mode di server agar bebas kedip (CLS = 0)

import { cookies } from "next/headers";
import { CityInternalLinks } from "@/components/seo/CityInternalLinks";
import { DecisionWorkspace } from "@/components/workspace/DecisionWorkspace";
import {
  fetchCitiesServer,
  fetchRecommendationServer,
  fetchShareMetaServer,
} from "@/lib/api-client";
import {
  COOKIE_CITY_KEY,
  COOKIE_MODE_KEY,
  resolveActivityMode,
  resolveCitySlug,
} from "@/lib/constants";

export default async function HomePage() {
  const cookieStore = await cookies();
  const initialCitySlug = resolveCitySlug(
    cookieStore.get(COOKIE_CITY_KEY)?.value
  );
  const initialActivity = resolveActivityMode(
    cookieStore.get(COOKIE_MODE_KEY)?.value
  );

  const [citiesPayload, initialRecommendation, initialShareMeta] =
    await Promise.all([
      fetchCitiesServer(),
      fetchRecommendationServer(initialCitySlug, initialActivity, {
        cacheMode: "no-store",
      }),
      fetchShareMetaServer(initialCitySlug, initialActivity),
    ]);

  return (
    <>
      <DecisionWorkspace
        initialCities={citiesPayload.cities}
        initialCitySlug={initialCitySlug}
        initialActivity={initialActivity}
        initialRecommendation={initialRecommendation}
        initialShareMeta={initialShareMeta}
        routeMode="home"
      />
      <CityInternalLinks currentCitySlug={initialCitySlug} />
    </>
  );
}
