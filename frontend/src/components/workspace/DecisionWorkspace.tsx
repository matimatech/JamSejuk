"use client";

// src/components/workspace/DecisionWorkspace.tsx
// Pengendali state interaktif utama tanpa login (SWR + localStorage + cookie + penanganan seluruh edge case PRD)

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import useSWR from "swr";
import { RefreshCw, WifiOff } from "lucide-react";
import { OneClickFeedbackBox } from "@/components/actions/OneClickFeedbackBox";
import { ShareScheduleButton } from "@/components/actions/ShareScheduleButton";
import { FreshnessBanner } from "@/components/decision/FreshnessBanner";
import { HeroDecisionCard } from "@/components/decision/HeroDecisionCard";
import { HourlyStripSection } from "@/components/decision/HourlyStripSection";
import { StaleCriticalCard } from "@/components/decision/StaleCriticalCard";
import { TopContextBar } from "@/components/workspace/TopContextBar";
import {
  fetchRecommendationClient,
  fetchShareMetaClient,
} from "@/lib/api-client";
import { UI_COPY } from "@/lib/copy";
import {
  ensureAnonClientId,
  readAndPruneFeedbackLocks,
  readStoredPreference,
  saveUserPreference,
  syncPreferenceCookies,
} from "@/lib/storage";
import type {
  ActivityMode,
  CityListItem,
  CitySlug,
  RecommendationResponse,
  ShareMetaResponse,
} from "@/types/api";

export interface DecisionWorkspaceProps {
  initialCities: CityListItem[];
  initialCitySlug: CitySlug;
  initialActivity: ActivityMode;
  initialRecommendation: RecommendationResponse | null;
  initialShareMeta?: ShareMetaResponse | null;
  routeMode: "home" | "city_page";
  hasExplicitUrlActivity?: boolean;
}

export function DecisionWorkspace({
  initialCities,
  initialCitySlug,
  initialActivity,
  initialRecommendation,
  initialShareMeta = null,
  routeMode,
  hasExplicitUrlActivity = false,
}: DecisionWorkspaceProps) {
  const router = useRouter();
  const [citySlug, setCitySlug] = useState<CitySlug>(initialCitySlug);
  const [activity, setActivity] = useState<ActivityMode>(initialActivity);

  // Sinkronisasi localStorage & pembersihan kunci feedback > 48 jam saat halaman dimuat
  useEffect(() => {
    readAndPruneFeedbackLocks();
    const stored = readStoredPreference();

    if (routeMode === "home") {
      if (stored) {
        syncPreferenceCookies(stored.city_slug, stored.activity);
        if (stored.city_slug !== initialCitySlug) {
          setCitySlug(stored.city_slug);
        }
        if (stored.activity !== initialActivity) {
          setActivity(stored.activity);
        }
      } else {
        ensureAnonClientId(initialCitySlug, initialActivity);
      }
      return;
    }

    // Pada /kota/[slug], kota pada URL selalu diutamakan (FR-01).
    // Jika tautan berbagi membawa ?activity=..., utamakan parameter tersebut.
    const urlActivityParam =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("activity")
        : null;
    if (
      urlActivityParam === "olahraga_lari" ||
      urlActivityParam === "komuter_motor" ||
      urlActivityParam === "santai_keluarga"
    ) {
      if (urlActivityParam !== activity) {
        setActivity(urlActivityParam);
      }
      if (!stored) {
        ensureAnonClientId(initialCitySlug, urlActivityParam);
      }
      return;
    }

    if (!hasExplicitUrlActivity && stored && stored.activity !== initialActivity) {
      setActivity(stored.activity);
    }
    if (!stored) {
      ensureAnonClientId(initialCitySlug, initialActivity);
    }
  }, [
    routeMode,
    initialCitySlug,
    initialActivity,
    hasExplicitUrlActivity,
  ]);

  const matchesInitialContext =
    citySlug === initialCitySlug && activity === initialActivity;

  const {
    data: recommendation,
    error,
    isValidating,
    mutate,
  } = useSWR<RecommendationResponse>(
    ["recommendation", citySlug, activity],
    ([, c, a]: [string, CitySlug, ActivityMode]) =>
      fetchRecommendationClient(c, a),
    {
      fallbackData:
        matchesInitialContext && initialRecommendation
          ? initialRecommendation
          : undefined,
      revalidateOnFocus: false,
      revalidateOnMount: !matchesInitialContext || initialRecommendation === null,
      keepPreviousData: true,
    }
  );

  const { data: shareMeta } = useSWR<ShareMetaResponse | null>(
    ["share-meta", citySlug, activity],
    ([, c, a]: [string, CitySlug, ActivityMode]) => fetchShareMetaClient(c, a),
    {
      fallbackData:
        matchesInitialContext && initialShareMeta ? initialShareMeta : undefined,
      revalidateOnFocus: false,
      revalidateOnMount: !matchesInitialContext || initialShareMeta === null,
    }
  );

  function handleSelectCity(nextCity: CitySlug) {
    saveUserPreference(nextCity, activity);
    setCitySlug(nextCity);
    if (routeMode === "city_page" && nextCity !== initialCitySlug) {
      router.push(`/kota/${nextCity}?activity=${activity}`);
    }
  }

  function handleSelectActivity(nextActivity: ActivityMode) {
    saveUserPreference(citySlug, nextActivity);
    setActivity(nextActivity);
  }

  const isStaleCritical =
    recommendation?.freshness.status === "stale_critical";

  return (
    <div>
      <TopContextBar
        cities={initialCities}
        selectedCitySlug={citySlug}
        selectedActivity={activity}
        onSelectCity={handleSelectCity}
        onSelectActivity={handleSelectActivity}
      />

      {!recommendation && !error ? (
        <div
          role="status"
          aria-live="polite"
          className="space-y-3 rounded-2xl border border-slate-200 bg-surface p-5 shadow-sm"
        >
          <div className="h-5 w-40 animate-pulse rounded-lg bg-slate-200" />
          <div className="h-24 w-full animate-pulse rounded-xl bg-slate-100" />
          <div className="h-16 w-full animate-pulse rounded-xl bg-slate-100" />
        </div>
      ) : null}

      {!recommendation && error ? (
        <section
          role="alert"
          className="rounded-2xl border border-slate-300 bg-surface p-5 text-center shadow-sm"
        >
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-status-caution-bg text-status-caution-fg">
            <WifiOff className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-3 text-base font-bold text-ink-primary">
            {UI_COPY.errors.serverUnreachable.title}
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">
            {UI_COPY.errors.serverUnreachable.body}
          </p>
          <button
            type="button"
            onClick={() => mutate()}
            disabled={isValidating}
            className="mt-4 inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-brand-primary px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-hover disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${isValidating ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>{UI_COPY.errors.serverUnreachable.button}</span>
          </button>
        </section>
      ) : null}

      {recommendation ? (
        <div className={isValidating ? "opacity-90 transition-opacity" : ""}>
          {isStaleCritical ? (
            <StaleCriticalCard
              updatedTimeShort={recommendation.freshness.updated_time_short}
              isRefreshing={isValidating}
              onRetry={() => mutate()}
            />
          ) : (
            <>
              <FreshnessBanner freshness={recommendation.freshness} />
              <HeroDecisionCard recommendation={recommendation} />
              <ShareScheduleButton
                recommendation={recommendation}
                shareMeta={shareMeta ?? null}
              />
              <OneClickFeedbackBox recommendation={recommendation} />
              <HourlyStripSection
                hourlyStrip={recommendation.hourly_strip}
                tzLabel={recommendation.city.tz_label}
              />
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}
