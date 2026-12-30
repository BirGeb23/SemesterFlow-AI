"use client";
import Link from "next/link";
import { useState, useRef, useEffect } from "react";
import { api, message, ApiFailure } from "@/lib/identity";
import { useData, read } from "./shared";
import { why } from "./risk";
import type { Plan } from "./agenda";

type Block = { task: string; start: number; end: number; fixed: boolean };
type Option = {
  id: string;
  strategy: string;
  gap: number;
  placed: number;
  fixed: number;
  unchanged: number;
  retained: number;
  moved: number;
  added: number;
  removed: number;
  partial: boolean;
  prefixes: number[];
  blocks: Block[];
  balances: { task: string; outstanding: number | null; reasons: string[] }[];
};
export type Group = {
  id: string;
  days: number;
  reason: string;
  receipt?: unknown;
  digest: string;
  expires_at: string;
  stale: boolean;
  options: Option[];
  revision: number;
  base_id: string;
  summary: {
    timezone: string;
    actual: number;
    baseline_stale: boolean;
    old: Block[];
    outside: Block[];
    in_range_known: number;
    capacity: number | null;
    minimum_shortage: number | null;
    reasons: string[];
    unknown: number;
    deadlines: { due: string; known: number; shortage: number | null }[];
    records: { task: string; assignment: string; reasons: string[] }[];
  };
};
const title = (o: Option) =>
  o.strategy === "routine" ? "Preserve routine" : "Protect deadlines";
export function preference(options: Option[], uncertain: boolean) {
  const [a, b] = options;
  if (!a || !b || uncertain) return "";
  if (a.prefixes.some((n, i) => n !== b.prefixes[i]))
    return (
      "Preferred for earlier deadlines" +
      (a.gap > b.gap
        ? " · leaves " + (a.gap - b.gap) + " more minutes unplaced overall."
        : ".")
    );
  if (a.unchanged > b.unchanged || a.retained > b.retained || a.moved < b.moved)
    return "Preferred for fewer changes with equal deadline coverage.";
  return "";
}
export function Recovery({ plan, initial }: { plan: Plan; initial?: Group }) {
  const data = useData();
  const [days, horizon] = useState(initial?.days ?? plan.days),
    [reason, choose] = useState(initial?.reason ?? "multiple"),
    [event, set] = useState<Group | undefined>(initial),
    [pending, wait] = useState(false),
    [error, fail] = useState(""),
    [notice, say] = useState(""),
    [ack, check] = useState(""),
    [open, toggle] = useState(
      () =>
        !!initial ||
        (typeof location !== "undefined" && location.hash === "#recovery"),
    );
  const attempt = useRef({ request: "", key: "" });
  const s = event?.summary;
  const stamp = (value: number | string) =>
    new Date(typeof value === "number" ? value * 60000 : value).toLocaleString(
      "en-GB",
      {
        timeZone: plan.zone,
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      },
    );
  const names = new Map(
    data.assignments
      .flatMap((a) => [a, ...a.subtasks])
      .map((a) => [a.id, a.title]),
  );
  const list = (items: Block[]) => (
    <ul>
      {items.map((b) => (
        <li key={b.task + b.start}>
          {stamp(b.start)} – {stamp(b.end)} ·{" "}
          {names.get(b.task) ?? "Previous coursework"}
          {b.fixed ? " · reserved" : ""}
        </li>
      ))}
    </ul>
  );
  useEffect(() => {
    if (!event || event.stale) return;
    let live = true;
    const refresh = async () => {
      try {
        const r: Group = await read("recovery/" + event.id);
        if (live && (r.stale || r.receipt)) set({ ...event, stale: true });
      } catch {
        if (live) set({ ...event, stale: true });
      }
    };
    const timer = setInterval(refresh, 30000);
    window.addEventListener("focus", refresh);
    return () => {
      live = false;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [event]);
  async function submit(action: string, option?: Option) {
    const path =
      "recovery/" + (action === "preview" ? action : event?.id + "/" + action);
    const body =
      action === "preview"
        ? {
            base_id: plan.id,
            revision: data.availability.revision,
            days,
            reason,
          }
        : {
            digest: event?.digest,
            ...(option
              ? { option_id: option.id, acknowledge_partial: ack === option.id }
              : {}),
          };
    const request = JSON.stringify([path, body]);
    if (attempt.current.request !== request)
      attempt.current = { request, key: crypto.randomUUID() };
    wait(true);
    say("");
    fail("");
    try {
      const result = await (
        await api(path, "POST", body, attempt.current.key)
      ).json();
      attempt.current.request = "";
      check("");
      if (action === "preview") {
        set(result);
        say("Comparison ready. Your active schedule is unchanged.");
      } else if (action === "reject") {
        set(undefined);
        say("Recovery rejected. Your plan and saved facts are unchanged.");
      } else {
        const active = await read("schedules/current");
        if (active.id !== result.selected) throw Error();
        location.reload();
      }
    } catch (e) {
      if (e instanceof ApiFailure && e.status === 401)
        location.replace("/login");
      if (e instanceof ApiFailure && e.status === 409) {
        attempt.current.request = "";
        set(undefined);
      }
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  const stale =
    event &&
    (event.stale ||
      event.base_id !== plan.id ||
      event.revision !== data.availability.revision);
  return (
    <section
      id="recovery"
      className="recovery panel"
      aria-label="Academic recovery"
    >
      <p className="kicker">Academic Recovery Mode</p>
      <h2>
        {plan.stale
          ? "Your plan needs a fresh review"
          : "Has your week changed?"}
      </h2>
      <p>See what can still fit and which sessions would move.</p>
      {!open ? (
        <button onClick={() => toggle(true)}>Review recovery</button>
      ) : (
        <>
          <h3>1 · Check what changed</h3>
          <p>
            Elapsed sessions alone tell us nothing about progress.{" "}
            <Link href="/workspace">Log actual work or update coursework</Link>{" "}
            and <Link href="/availability">confirm available time</Link> first.
            Saved changes remain even if you reject every option.
          </p>
          <div className="actions">
            <label>
              Reason for review
              <select
                disabled={pending}
                value={reason}
                onChange={(e) => {
                  choose(e.target.value);
                  set(undefined);
                }}
              >
                {Object.entries({
                  multiple: "Several changes",
                  missed: "Missed study time",
                  availability: "Less time available",
                  effort: "Revised effort",
                  deadline: "Confirmed deadline change",
                }).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Recovery horizon
              <select
                disabled={pending}
                value={days}
                onChange={(e) => {
                  horizon(Number(e.target.value));
                  set(undefined);
                }}
              >
                {Array.from({ length: 14 }, (_, i) => (
                  <option key={i} value={i + 1}>
                    {i + 1} {i ? "days" : "day"} including today
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button disabled={pending} onClick={() => submit("preview")}>
            {event ? "Regenerate recovery" : "Compare recovery options"}
          </button>
          <p role="status">{pending ? "Checking saved records…" : notice}</p>
          {error && (
            <p role="alert">
              {error}{" "}
              <button onClick={() => location.reload()}>Reload records</button>
            </p>
          )}
          {event && s && (
            <>
              <h3>2 · Compare with your current plan</h3>
              {stale && (
                <p role="alert">
                  This comparison is stale. Reload records and regenerate.
                </p>
              )}
              <p>
                Base {event.base_id.slice(0, 8)} · {s.timezone} · Review by{" "}
                {stamp(event.expires_at)}
              </p>
              <p>
                {s.actual} min logged on open coursework · {s.in_range_known}{" "}
                known min due · {s.capacity ?? "Unknown"} min free capacity
                before new placements
              </p>
              {s.baseline_stale && (
                <p>
                  Your old plan uses earlier facts. Its sessions are shown for
                  comparison only.
                </p>
              )}
              <details>
                <summary>Existing sessions</summary>
                {list(s.old)}
              </details>
              {s.outside.length > 0 ? (
                <>
                  <p>
                    Extend the horizon to include these sessions before
                    replacing your schedule.
                  </p>
                  {list(s.outside)}
                </>
              ) : !event.options.length ? (
                <p>
                  No usable replacement. Check availability, estimates and
                  deadlines.
                </p>
              ) : null}
              <p>
                Every option uses the same availability and deadline limits.
                Shortages overlap and cannot be added.
              </p>
              <div className="recovery-grid">
                {event.options.map((o, i) => (
                  <article key={o.id}>
                    <h3>{title(o)}</h3>
                    <p>
                      {i === 0 &&
                        preference(
                          event.options,
                          Boolean(
                            s.reasons.length ||
                            s.unknown ||
                            s.minimum_shortage === null,
                          ),
                        )}
                    </p>
                    <p>
                      {o.strategy === "routine"
                        ? "Favor keeping familiar times where possible."
                        : "Give earlier deadlines and prerequisites priority."}
                    </p>
                    <strong>
                      {o.placed + o.fixed} min scheduled on time · {o.gap} min
                      unplaced in range
                    </strong>
                    <p>
                      {o.fixed} fixed + {o.placed} flexible minutes
                    </p>
                    <p>
                      {o.unchanged} unchanged sessions · {o.retained} min
                      retained · {o.moved} moved · {o.added} added · {o.removed}{" "}
                      removed
                    </p>
                    <details>
                      <summary>Proposed sessions</summary>
                      {list(o.blocks)}
                    </details>
                    <h4>What still needs your attention</h4>
                    {s.minimum_shortage === null ? (
                      <p>
                        Capacity is uncertain. Review your availability and
                        reservations.
                      </p>
                    ) : (
                      <p>
                        Proven minimum shortage: {s.minimum_shortage} min.{" "}
                        {o.gap > s.minimum_shortage &&
                          "Additional unplaced minutes may still fit."}
                      </p>
                    )}
                    {s.deadlines.map((d, j) => (
                      <p key={d.due}>
                        By {stamp(d.due)} · {d.known} min due · {o.prefixes[j]}{" "}
                        unplaced · minimum shortage {d.shortage ?? "unknown"}
                      </p>
                    ))}
                    {o.gap > 0 && (
                      <p>
                        Check whether genuine study time is available. Consider
                        contacting your instructor about unresolved deadlines.
                        No extension is assumed.
                      </p>
                    )}
                    {o.balances.map((b) => {
                      const record = s.records.find((x) => x.task === b.task);
                      return record &&
                        (b.reasons.length || record.reasons.length) ? (
                        <p key={b.task}>
                          <Link href={"/assignments/" + record.assignment}>
                            {names.get(b.task) ?? "Review assignment"}
                          </Link>{" "}
                          · {b.outstanding ?? "Unknown"} min outstanding ·{" "}
                          {[
                            ...record.reasons.map(
                              (r) => why[r] ?? r.replaceAll("_", " "),
                            ),
                            ...b.reasons,
                          ].join(" · ")}
                        </p>
                      ) : null;
                    })}
                    {o.partial && (
                      <label>
                        <input
                          type="checkbox"
                          checked={ack === o.id}
                          onChange={(e) => check(e.target.checked ? o.id : "")}
                        />{" "}
                        I acknowledge unresolved work for {title(o)}
                      </label>
                    )}
                    <button
                      disabled={pending || stale || (o.partial && ack !== o.id)}
                      onClick={() => submit("apply", o)}
                    >
                      Approve {title(o)}
                    </button>
                  </article>
                ))}
              </div>
              <h3>3 · Decide</h3>
              <p>
                Approval replaces this schedule once. Check the new active
                schedule after reload. Returning to older times requires a fresh
                preview.
              </p>
              <button disabled={pending} onClick={() => submit("reject")}>
                Reject options and keep current plan
              </button>
            </>
          )}
        </>
      )}
      {plan.event_id && (
        <p role="status">Recovery active · version {plan.id.slice(0, 8)}</p>
      )}
    </section>
  );
}
