"use client";

// src/components/actions/OneClickFeedbackBox.tsx
// Umpan balik kenyamanan 1-klik (< 50ms optimistic lock jamsejuk_fb_locks_v1, prune > 48j, & rollback saat error)

import { useEffect, useState } from "react";
import { CheckCircle2, ThumbsDown, ThumbsUp } from "lucide-react";
import { ApiClientError, postFeedbackClient } from "@/lib/api-client";
import { UI_COPY } from "@/lib/copy";
import {
  ensureAnonClientId,
  getFeedbackLock,
  removeFeedbackLock,
  setFeedbackLock,
} from "@/lib/storage";
import type { RecommendationResponse } from "@/types/api";

interface OneClickFeedbackBoxProps {
  recommendation: RecommendationResponse;
}

type SubmissionState =
  | "idle"
  | "optimistic_locked"
  | "confirmed_locked"
  | "duplicate_locked";

export function OneClickFeedbackBox({
  recommendation,
}: OneClickFeedbackBoxProps) {
  const targetWindow =
    recommendation.decision_status === "no_ideal_window"
      ? recommendation.least_risk_window
      : recommendation.best_windows[0] ?? recommendation.least_risk_window;

  const citySlug = recommendation.city.slug;
  const tzLabel = recommendation.city.tz_label;
  const activity = recommendation.activity;
  const hourSlotUtc = targetWindow?.hour_slot_utc ?? "";

  const [submissionState, setSubmissionState] =
    useState<SubmissionState>("idle");
  const [lockedChoice, setLockedChoice] = useState<boolean | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!hourSlotUtc) {
      setSubmissionState("idle");
      setLockedChoice(null);
      setErrorMessage(null);
      return;
    }
    const existingLock = getFeedbackLock(citySlug, activity, hourSlotUtc);
    if (existingLock) {
      setLockedChoice(existingLock.is_comfortable);
      setSubmissionState("confirmed_locked");
      setErrorMessage(null);
    } else {
      setLockedChoice(null);
      setSubmissionState("idle");
      setErrorMessage(null);
    }
  }, [citySlug, activity, hourSlotUtc]);

  // Sembunyikan saat stale_critical atau jika tidak ada slot jendela target
  if (
    recommendation.freshness.status === "stale_critical" ||
    !targetWindow ||
    !hourSlotUtc
  ) {
    return null;
  }

  async function handleVote(isComfortable: boolean) {
    if (!targetWindow || submissionState !== "idle") {
      return;
    }

    // 1. Optimistic lock seketika (< 50 ms) di memori UI & localStorage
    setErrorMessage(null);
    setLockedChoice(isComfortable);
    setSubmissionState("optimistic_locked");
    setFeedbackLock(citySlug, activity, targetWindow.hour_slot_utc, isComfortable);

    const anonClientId = ensureAnonClientId(citySlug, activity);

    // 2. Kirim idempotent ke FastAPI di latar belakang
    try {
      const res = await postFeedbackClient({
        city_slug: citySlug,
        activity,
        hour_slot_utc: targetWindow.hour_slot_utc,
        is_comfortable: isComfortable,
        displayed_score: targetWindow.comfort_score,
        data_source_type: recommendation.data_source.type,
        anon_client_id: anonClientId,
      });

      if (res.duplicate_ignored) {
        setSubmissionState("duplicate_locked");
      } else {
        setSubmissionState("confirmed_locked");
      }
    } catch (err) {
      // 3. Rollback otomatis apabila jaringan gagal, timeout, HTTP 429, atau HTTP 5xx
      removeFeedbackLock(citySlug, activity, targetWindow.hour_slot_utc);
      setLockedChoice(null);
      setSubmissionState("idle");

      if (err instanceof ApiClientError && err.status === 429) {
        setErrorMessage(UI_COPY.feedback.rateLimitErrorRollback);
      } else {
        setErrorMessage(UI_COPY.feedback.networkErrorRollback);
      }
    }
  }

  const isLocked = submissionState !== "idle" && lockedChoice !== null;
  const choiceLabel = lockedChoice
    ? UI_COPY.feedback.positiveButton
    : UI_COPY.feedback.negativeButton;

  return (
    <section
      aria-label="Penilaian kenyamanan lapangan"
      className="mt-4 rounded-2xl border border-slate-200 bg-surface p-4 shadow-sm"
    >
      {isLocked ? (
        <div role="status" className="flex items-start gap-3">
          <CheckCircle2
            className="mt-0.5 h-5 w-5 shrink-0 text-brand-primary"
            aria-hidden="true"
          />
          <div className="text-xs leading-relaxed">
            <p className="font-semibold text-ink-primary">
              {submissionState === "duplicate_locked"
                ? UI_COPY.feedback.duplicateIgnoredStatus
                : UI_COPY.feedback.optimisticSuccess}
            </p>
            <p className="mt-1 text-ink-muted">
              {UI_COPY.feedback.lockedStatus(
                choiceLabel,
                targetWindow.start_local,
                targetWindow.end_local,
                tzLabel
              )}
            </p>
          </div>
        </div>
      ) : (
        <div>
          <p className="text-sm font-semibold text-ink-primary">
            {UI_COPY.feedback.prompt}
          </p>
          <p className="mt-0.5 text-xs text-ink-muted">
            Slot acuan: {targetWindow.start_local} - {targetWindow.end_local}{" "}
            {tzLabel}
          </p>

          <div className="mt-3 grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => handleVote(true)}
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl border border-emerald-200 bg-status-ideal-bg px-3 py-2.5 text-sm font-semibold text-status-ideal-fg transition-opacity hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-status-ideal-fg/40"
            >
              <ThumbsUp className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{UI_COPY.feedback.positiveButton}</span>
            </button>

            <button
              type="button"
              onClick={() => handleVote(false)}
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl border border-slate-200 bg-slate-100 px-3 py-2.5 text-sm font-semibold text-ink-primary transition-colors hover:bg-slate-200 focus:outline-none focus:ring-2 focus:ring-slate-400/40"
            >
              <ThumbsDown className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{UI_COPY.feedback.negativeButton}</span>
            </button>
          </div>

          {errorMessage ? (
            <p
              role="alert"
              className="mt-2.5 rounded-xl bg-status-caution-bg px-3 py-2 text-xs font-medium text-status-caution-fg"
            >
              {errorMessage}
            </p>
          ) : null}
        </div>
      )}
    </section>
  );
}
