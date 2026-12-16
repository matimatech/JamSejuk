// src/lib/api-client.ts
// Klien HTTP terpusat untuk Server Components (SSR/ISR/Edge OG) & Browser (SWR/Feedback)
// Dilengkapi penanganan gagal koneksi yang anggun agar `npm run build` selalu sukses (exit 0) saat FastAPI offline.

import {
  DEFAULT_CITY_SLUG,
  ISR_REVALIDATE_SECONDS,
  V1_FALLBACK_CITY_LIST,
} from "@/lib/constants";
import type {
  ActivityMode,
  ApiErrorEnvelope,
  CitiesListResponse,
  CitySlug,
  FeedbackCreateRequest,
  FeedbackCreateResponse,
  RecommendationResponse,
  ShareMetaResponse,
} from "@/types/api";

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

export function getServerApiBaseUrl(): string {
  const raw =
    process.env.INTERNAL_API_BASE_URL ||
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    "http://localhost:8000/api/v1";
  return raw.replace(/\/+$/, "");
}

export function getBrowserApiBaseUrl(): string {
  const raw =
    process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";
  return raw.replace(/\/+$/, "");
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit & { next?: { revalidate?: number } },
  timeoutMs: number
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, {
      ...init,
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}

// ============================================================================
// 1. Pemanggilan Server-Side (SSR, ISR, Sitemap, & Edge /api/og) - Anti-Crash
// ============================================================================

export async function fetchCitiesServer(
  revalidateSeconds: number = ISR_REVALIDATE_SECONDS
): Promise<CitiesListResponse> {
  const baseUrl = getServerApiBaseUrl();
  try {
    const res = await fetchWithTimeout(
      `${baseUrl}/cities`,
      {
        next: { revalidate: revalidateSeconds },
        headers: { Accept: "application/json" },
      },
      2000
    );
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return (await res.json()) as CitiesListResponse;
  } catch {
    return {
      updated_at_utc: "2026-12-16T00:00:00Z",
      default_city_slug: DEFAULT_CITY_SLUG,
      cities: V1_FALLBACK_CITY_LIST,
    };
  }
}

export async function fetchRecommendationServer(
  citySlug: CitySlug,
  activity: ActivityMode,
  options?: { revalidateSeconds?: number; cacheMode?: RequestCache }
): Promise<RecommendationResponse | null> {
  const baseUrl = getServerApiBaseUrl();
  const params = new URLSearchParams({ activity });
  try {
    const fetchInit: RequestInit & { next?: { revalidate?: number } } = {
      headers: { Accept: "application/json" },
    };
    if (options?.cacheMode) {
      fetchInit.cache = options.cacheMode;
    } else {
      fetchInit.next = {
        revalidate: options?.revalidateSeconds ?? ISR_REVALIDATE_SECONDS,
      };
    }

    const res = await fetchWithTimeout(
      `${baseUrl}/cities/${encodeURIComponent(citySlug)}/recommendations?${params.toString()}`,
      fetchInit,
      2000
    );
    if (!res.ok) {
      return null;
    }
    return (await res.json()) as RecommendationResponse;
  } catch {
    return null;
  }
}

export async function fetchShareMetaServer(
  citySlug: CitySlug,
  activity: ActivityMode,
  timeoutMs: number = 1500
): Promise<ShareMetaResponse | null> {
  const baseUrl = getServerApiBaseUrl();
  const params = new URLSearchParams({ activity });
  try {
    const res = await fetchWithTimeout(
      `${baseUrl}/cities/${encodeURIComponent(citySlug)}/share-meta?${params.toString()}`,
      {
        next: { revalidate: ISR_REVALIDATE_SECONDS },
        headers: { Accept: "application/json" },
      },
      timeoutMs
    );
    if (!res.ok) {
      return null;
    }
    return (await res.json()) as ShareMetaResponse;
  } catch {
    return null;
  }
}

// ============================================================================
// 2. Pemanggilan Browser-Side (SWR & Feedback 1-Klik)
// ============================================================================

async function parseApiError(res: Response): Promise<ApiClientError> {
  try {
    const body = (await res.json()) as Partial<ApiErrorEnvelope>;
    if (body?.error?.code && body?.error?.message) {
      return new ApiClientError(res.status, body.error.code, body.error.message);
    }
  } catch {
    // Abaikan jika bukan JSON
  }
  return new ApiClientError(
    res.status,
    `HTTP_${res.status}`,
    `Permintaan gagal dengan status ${res.status}`
  );
}

export async function fetchRecommendationClient(
  citySlug: CitySlug,
  activity: ActivityMode
): Promise<RecommendationResponse> {
  const baseUrl = getBrowserApiBaseUrl();
  const params = new URLSearchParams({ activity });
  const res = await fetchWithTimeout(
    `${baseUrl}/cities/${encodeURIComponent(citySlug)}/recommendations?${params.toString()}`,
    {
      method: "GET",
      headers: { Accept: "application/json" },
    },
    6000
  );
  if (!res.ok) {
    throw await parseApiError(res);
  }
  return (await res.json()) as RecommendationResponse;
}

export async function fetchShareMetaClient(
  citySlug: CitySlug,
  activity: ActivityMode
): Promise<ShareMetaResponse | null> {
  const baseUrl = getBrowserApiBaseUrl();
  const params = new URLSearchParams({ activity });
  try {
    const res = await fetchWithTimeout(
      `${baseUrl}/cities/${encodeURIComponent(citySlug)}/share-meta?${params.toString()}`,
      {
        method: "GET",
        headers: { Accept: "application/json" },
      },
      4000
    );
    if (!res.ok) {
      return null;
    }
    return (await res.json()) as ShareMetaResponse;
  } catch {
    return null;
  }
}

export async function postFeedbackClient(
  payload: FeedbackCreateRequest
): Promise<FeedbackCreateResponse> {
  const baseUrl = getBrowserApiBaseUrl();
  const res = await fetchWithTimeout(
    `${baseUrl}/feedback`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(payload),
    },
    5000
  );
  if (!res.ok) {
    throw await parseApiError(res);
  }
  return (await res.json()) as FeedbackCreateResponse;
}
