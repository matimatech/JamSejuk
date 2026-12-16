import { describe, expect, it } from "vitest";
import {
  COOKIE_CITY_KEY,
  COOKIE_MODE_KEY,
  FEEDBACK_LOCK_TTL_MS,
  STORAGE_FB_LOCKS_KEY,
  STORAGE_PREF_KEY,
} from "@/lib/constants";
import {
  getFeedbackLock,
  readAndPruneFeedbackLocks,
  readStoredPreference,
  removeFeedbackLock,
  saveUserPreference,
  setFeedbackLock,
} from "@/lib/storage";

describe("FE-UT-01: Persistensi localStorage, cookie SSR, & pemangkasan lock 48 jam", () => {
  it("menyimpan preferensi kota & aktivitas ke jamsejuk_pref_v1 dengan UUID anonim stabil dan menyinkronkan cookie", () => {
    const first = saveUserPreference("makassar", "komuter_motor", 1_700_000_000_000);
    expect(first.city_slug).toBe("makassar");
    expect(first.activity).toBe("komuter_motor");
    expect(first.anon_client_id.length).toBeGreaterThanOrEqual(8);

    const raw = window.localStorage.getItem(STORAGE_PREF_KEY);
    expect(raw).not.toBeNull();
    expect(document.cookie).toContain(`${COOKIE_CITY_KEY}=makassar`);
    expect(document.cookie).toContain(`${COOKIE_MODE_KEY}=komuter_motor`);

    // Saat pengguna mengganti kota/mode lagi, anon_client_id wajib tetap sama
    const second = saveUserPreference("jayapura", "santai_keluarga", 1_700_000_050_000);
    expect(second.anon_client_id).toBe(first.anon_client_id);

    const loaded = readStoredPreference();
    expect(loaded).toEqual({
      version: 1,
      city_slug: "jayapura",
      activity: "santai_keluarga",
      anon_client_id: first.anon_client_id,
      updated_at_ms: 1_700_000_050_000,
    });
  });

  it("memangkas otomatis kunci jamsejuk_fb_locks_v1 yang berusia > 48 jam dan mempertahankan kunci aktif", () => {
    const baseNow = 1_800_000_000_000;
    const expiredTimestamp = baseNow - FEEDBACK_LOCK_TTL_MS - 1000; // > 48 jam lalu
    const freshTimestamp = baseNow - 2 * 60 * 60 * 1000; // 2 jam lalu

    setFeedbackLock(
      "bandung",
      "olahraga_lari",
      "2026-12-14T09:00:00Z",
      true,
      expiredTimestamp
    );
    setFeedbackLock(
      "bandung",
      "olahraga_lari",
      "2026-12-16T09:00:00Z",
      false,
      freshTimestamp
    );

    // Baca pada waktu baseNow -> kunci kedaluwarsa wajib hilang dari hasil maupun localStorage
    const pruned = readAndPruneFeedbackLocks(baseNow);
    expect(
      pruned.locks["bandung:olahraga_lari:2026-12-14T09:00:00Z"]
    ).toBeUndefined();
    expect(
      pruned.locks["bandung:olahraga_lari:2026-12-16T09:00:00Z"]
    ).toEqual({
      is_comfortable: false,
      locked_at_ms: freshTimestamp,
    });

    const persistedAfterPrune = JSON.parse(
      window.localStorage.getItem(STORAGE_FB_LOCKS_KEY) ?? "{}"
    );
    expect(
      Object.keys(persistedAfterPrune.locks)
    ).toEqual(["bandung:olahraga_lari:2026-12-16T09:00:00Z"]);
  });

  it("mendukung penghapusan kunci spesifik (removeFeedbackLock) untuk rollback saat pengiriman gagal", () => {
    const now = 1_800_000_000_000;
    setFeedbackLock(
      "surabaya",
      "komuter_motor",
      "2026-12-16T10:00:00Z",
      true,
      now
    );
    expect(
      getFeedbackLock("surabaya", "komuter_motor", "2026-12-16T10:00:00Z", now)
    ).not.toBeNull();

    removeFeedbackLock(
      "surabaya",
      "komuter_motor",
      "2026-12-16T10:00:00Z",
      now
    );
    expect(
      getFeedbackLock("surabaya", "komuter_motor", "2026-12-16T10:00:00Z", now)
    ).toBeNull();
  });
});
