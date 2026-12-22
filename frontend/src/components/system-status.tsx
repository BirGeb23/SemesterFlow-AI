"use client";

import { useEffect, useState } from "react";
import { checkHealth, type CheckResult } from "../lib/api/health";

const messages = {
  checking: ["Checking connection", "Contacting the SemesterFlow API…"],
  connected: ["Connected", "The SemesterFlow API is responding."],
  offline: [
    "Backend unavailable",
    "Check that FastAPI is running, then try again.",
  ],
  invalid: [
    "Unexpected response",
    "Check that the API address points to SemesterFlow.",
  ],
  timeout: [
    "Connection timed out",
    "The API took longer than five seconds to respond.",
  ],
};

export function SystemStatus() {
  const [state, setState] = useState<CheckResult | "checking">("checking");
  const [checked, setChecked] = useState("");
  const busy = state === "checking";
  const success = state === "connected";
  useEffect(() => {
    if (!busy) return;
    const controller = new AbortController();
    checkHealth(controller.signal).then((result) => {
      if (controller.signal.aborted) return;
      setChecked(
        new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        }),
      );
      setState(result);
    });
    return () => controller.abort();
  }, [busy]);

  return (
    <div className="p-6 sm:p-9">
      <h1
        id="title"
        className="mb-4 text-xs font-semibold uppercase tracking-[.16em] text-[#645aa0]"
      >
        System status
      </h1>
      <div role="status" aria-atomic="true">
        <div className="flex items-center gap-3">
          <span
            aria-hidden="true"
            className={
              busy
                ? "indicator waiting"
                : success
                  ? "indicator ready"
                  : "indicator error"
            }
          />
          <h2 className="text-[1.65rem] sm:text-[2rem] font-semibold leading-tight tracking-tight">
            {messages[state][0]}
          </h2>
        </div>
        <p className="mt-2 text-[#605e73]">{messages[state][1]}</p>
      </div>
      <div className="mt-7 flex flex-wrap items-center justify-between gap-4 border-t border-[#eceaf2] pt-6">
        <p className="text-sm tabular-nums text-[#68677c]">
          {checked ? "Last checked " + checked : "Checking API…"}
        </p>
        <button
          type="button"
          disabled={busy}
          onClick={() => setState("checking")}
          className="flex items-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold bg-[#5743c3] text-white hover:bg-[#4531a6] focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-[#5944c9] cursor-pointer disabled:opacity-75 disabled:cursor-wait"
        >
          <svg
            aria-hidden="true"
            className={busy ? "motion-safe:animate-spin" : ""}
            width="17"
            height="17"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M20 10a8 8 0 1 0-.9 6M20 4v6h-6" />
          </svg>
          {busy ? "Checking…" : success ? "Check again" : "Retry"}
        </button>
      </div>
    </div>
  );
}
