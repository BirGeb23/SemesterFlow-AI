"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { read, useData } from "./shared";

type Entry = {
  task: string;
  assignment: string;
  minutes: number | null;
  due: string | null;
  remaining_minutes: number | null;
  reasons: string[];
};
type Deadline = {
  due: string;
  remaining_minutes: number;
  known: number;
  credit: number | null;
  capacity: number | null;
  margin: number | null;
  shortage: number | null;
  urgency: string;
  tasks: string[];
};
type Report = {
  days: number;
  timezone: string;
  assessed_at: string;
  next_assessment: string;
  start_date: string;
  end_date: string;
  revision: number;
  active_version: string | null;
  urgency: string;
  needs_review: boolean;
  known_minutes: number;
  in_range_known: number;
  unknown: number;
  capacity: number | null;
  minimum_shortage: number | null;
  overall_shortage: number | null;
  coverage: string;
  reasons: string[];
  evidence: string[];
  records: Entry[];
  deadlines: Deadline[];
};
const labels: Record<string, string> = {
  critical: "Critical",
  high: "High",
  moderate: "Moderate",
  low: "Low",
  review: "Needs review",
  empty: "No open work",
};
export const why: Record<string, string> = {
  missing_availability: "Add study availability before assessing capacity.",
  outside_coverage: "Your availability rules do not cover these dates.",
  partial_record:
    "Use whole-minute times for deadlines and protected intervals.",
  ambiguous_time: "Check for missing or repeated local times.",
  reservation_conflict: "Review conflicting bookings, study limits or locks.",
  reservation_prerequisite: "Check prerequisites for reserved sessions.",
  missing_estimate: "Add an estimate",
  exhausted_estimate: "Estimate used up. Revise remaining effort",
  confirm_completion: "Confirm completion",
  unknown_prerequisite: "Check prerequisite effort",
  confirm_time: "Confirm the due time",
  missing_deadline: "Add a deadline",
  overdue: "Overdue",
  beyond_horizon: "Due after this range",
};
function duration(n: number) {
  const m = Math.abs(n);
  return (
    [
      Math.floor(m / 1440) ? Math.floor(m / 1440) + "d" : "",
      m % 1440 >= 60 ? Math.floor((m % 1440) / 60) + "h" : "",
      m % 60 ? (m % 60) + "m" : "",
    ]
      .filter(Boolean)
      .join(" ") || "0m"
  );
}
export function Risk({
  days = 7,
  detail = false,
}: {
  days?: number;
  detail?: boolean;
}) {
  const data = useData();
  const [result, set] = useState<Report>();
  const [status, show] = useState("Checking workload…");
  const [retry, again] = useState(0);
  useEffect(() => {
    let request = 0,
      timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      const id = ++request;
      clearTimeout(timer);
      show("Checking workload…");
      const started = Date.now();
      try {
        const r: Report = await read("risks?days=" + days);
        if (id !== request) return;
        if (!Array.isArray(r.deadlines) || r.days !== days) throw Error();
        const until =
          Date.parse(r.next_assessment) -
          Date.parse(r.assessed_at) -
          (Date.now() - started);
        if (until <= 0) {
          show("Assessment expired. Refreshing…");
          timer = setTimeout(refresh, 300);
          return;
        }
        set(r);
        show("");
        timer = setTimeout(refresh, Math.min(30000, until));
      } catch {
        if (id === request) {
          show("Workload check unavailable. Try again.");
          timer = setTimeout(refresh, 30000);
        }
      }
    }
    void refresh();
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      request++;
      clearTimeout(timer);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [days, data, retry]);
  const r = result;
  if (status || !r || r.days !== days)
    return (
      <section aria-label="Workload check">
        <p role="status">{status || "Checking workload…"}</p>
        {status.includes("unavailable") && (
          <button onClick={() => again((x) => x + 1)}>Retry assessment</button>
        )}
      </section>
    );
  const stamp = (iso: string) =>
    new Date(iso).toLocaleString("en-US", {
      timeZone: r.timezone,
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  const due = (iso: string, n: number) =>
    stamp(iso) + " · " + duration(n) + (n > 0 ? " left" : " overdue");
  const next = r.deadlines[0];
  return (
    <section className="risk" aria-label="Workload check">
      <div className="risk-top">
        <h2>Workload check</h2>
        <strong data-risk={r.urgency} role="status">
          {labels[r.urgency]}
        </strong>
      </div>
      <small>
        All courses · {r.start_date} – {r.end_date} · {r.timezone}
      </small>
      {!detail &&
        r.active_version &&
        (r.needs_review || r.urgency !== "low") && (
          <p>
            <Link href="/schedule#recovery">Review recovery options →</Link>
          </p>
        )}
      {r.records.length === 0 ? (
        <p>Add coursework to check your deadlines.</p>
      ) : (
        <>
          <div className="risk-grid">
            <div>
              <b>{r.known_minutes} min known</b>remaining work
            </div>
            <div>
              <b>{r.unknown}</b>unknown estimates
            </div>
            <div>
              <b>{r.capacity === null ? "Unknown" : r.capacity + " min max"}</b>
              free time at most
            </div>
          </div>
          <p>
            {r.in_range_known} min due in this range. Free time assumes an
            immediate start in declared windows, excluding fixed bookings.
            Breaks and task order may reduce it.
          </p>
          {why[r.coverage] && (
            <p>
              {why[r.coverage]}{" "}
              <Link href="/availability">Review availability</Link>
            </p>
          )}
          {r.coverage === "zero" && (
            <p>No free study time remains in the declared windows.</p>
          )}
          {r.reasons.includes("overdue") && (
            <p>Overdue work is shown separately from future deadlines.</p>
          )}
          {!!r.minimum_shortage && (
            <p className="deficit">
              At least {r.minimum_shortage} min short across deadlines.
              {r.unknown > 0
                ? " Missing estimates could increase this gap."
                : ""}
            </p>
          )}
          {!!r.overall_shortage && (
            <p>
              Across the entire range, at least {r.overall_shortage} min exceed
              available time. These gaps overlap.
            </p>
          )}
          {r.evidence.includes("verified_fit") && (
            <p>Verified fit · Your current schedule covers this work.</p>
          )}
          {r.evidence.includes("heuristic_gap") && (
            <p>
              The scheduler left work unplaced. Another arrangement may fit.
            </p>
          )}
          {r.evidence.includes("undetermined") && (
            <p>Needs review · A complete fit is unconfirmed.</p>
          )}
          {r.reasons.includes("stale_plan") && (
            <p>
              Current plan is stale or covers different dates. Check fresh times
              before relying on it.
            </p>
          )}
          {next && (
            <p>Next deadline · {due(next.due, next.remaining_minutes)}</p>
          )}
          {detail ? (
            <details>
              <summary>Deadline breakdown ({r.deadlines.length})</summary>
              <p>
                Totals include all earlier deadlines in this range. Never add
                the gaps together.
              </p>
              {r.deadlines.map((d) => (
                <div className="risk-line" key={d.due}>
                  <strong>
                    {due(d.due, d.remaining_minutes)} · {labels[d.urgency]}
                  </strong>
                  <p>
                    {d.known} min due
                    {d.credit !== null && " · " + d.credit + " min reserved"}
                    {d.capacity !== null &&
                      " · up to " + d.capacity + " min free"}
                  </p>
                  {d.margin !== null && (
                    <p>
                      {d.margin < 0
                        ? "At least " +
                          -d.margin +
                          " min short by this deadline"
                        : "At most " + d.margin + " min spare"}
                    </p>
                  )}
                </div>
              ))}
            </details>
          ) : (
            <Link href="/schedule">See deadline breakdown →</Link>
          )}
          {r.records.some((t) => detail || t.reasons.length > 0) && (
            <details>
              <summary>Review coursework</summary>
              {r.records
                .filter((t) => detail || t.reasons.length)
                .map((t) => {
                  const a = data.assignments.find((a) => a.id === t.assignment);
                  const step = a?.subtasks.find((x) => x.id === t.task);
                  return (
                    <div className="risk-line" key={t.task}>
                      <Link href={"/assignments/" + t.assignment}>
                        Review {a?.title || "assignment"}
                        {step && " / " + step.title}
                      </Link>
                      <p>
                        {t.minutes === null
                          ? "Unknown effort"
                          : t.minutes + " min"}
                        {t.due && " · " + due(t.due, t.remaining_minutes ?? 0)}
                      </p>
                      <p>{t.reasons.map((k) => why[k]).join(" · ")}</p>
                    </div>
                  );
                })}
            </details>
          )}
        </>
      )}
      <small>
        Checked {stamp(r.assessed_at)} · Saved records only
        {detail ? ", excludes previews" : ""}
      </small>
    </section>
  );
}
