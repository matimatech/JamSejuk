"use client";

// src/components/actions/MetricTooltip.tsx
// Tombol info ramah sentuhan HP (>= 44x44px) yang menampilkan penjelasan awam 1 kalimat

import { useEffect, useId, useRef, useState } from "react";
import { Info, X } from "lucide-react";
import { TOOLTIP_COPY, type TooltipCopyKey } from "@/lib/copy";

interface MetricTooltipProps {
  copyKey: TooltipCopyKey;
  compactLabel?: string;
}

export function MetricTooltip({ copyKey, compactLabel }: MetricTooltipProps) {
  const [open, setOpen] = useState(false);
  const popoverId = useId();
  const wrapperRef = useRef<HTMLSpanElement | null>(null);
  const entry = TOOLTIP_COPY[copyKey];

  useEffect(() => {
    if (!open) {
      return;
    }
    function handleOutsideClick(event: MouseEvent | TouchEvent) {
      if (
        wrapperRef.current &&
        event.target instanceof Node &&
        !wrapperRef.current.contains(event.target)
      ) {
        setOpen(false);
      }
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("touchstart", handleOutsideClick);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("touchstart", handleOutsideClick);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  return (
    <span ref={wrapperRef} className="relative inline-flex items-center">
      <button
        type="button"
        aria-label={`Penjelasan ${entry.label}`}
        aria-expanded={open}
        aria-controls={popoverId}
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center gap-1 rounded-lg px-1.5 text-xs font-medium text-ink-muted transition-colors hover:bg-slate-100 hover:text-brand-primary focus:outline-none focus:ring-2 focus:ring-brand-primary/40"
      >
        {compactLabel ? <span>{compactLabel}</span> : null}
        <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      </button>

      {open ? (
        <span
          id={popoverId}
          role="tooltip"
          className="absolute bottom-full left-1/2 z-30 mb-1.5 w-64 -translate-x-1/2 rounded-xl border border-slate-200 bg-ink-primary p-3 text-left text-xs leading-relaxed text-white shadow-lg"
        >
          <span className="mb-1 flex items-center justify-between gap-2 font-semibold text-brand-soft">
            <span>{entry.label}</span>
            <button
              type="button"
              aria-label="Tutup penjelasan"
              onClick={() => setOpen(false)}
              className="inline-flex h-6 w-6 items-center justify-center rounded-md text-slate-300 hover:bg-slate-800 hover:text-white"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </span>
          <span className="block font-normal text-slate-100">{entry.text}</span>
        </span>
      ) : null}
    </span>
  );
}
