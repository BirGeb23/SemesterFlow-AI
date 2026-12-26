"use client";
import Link from "next/link";
import { useData } from "./shared";
type Block = {
  id: string;
  assignment_id: string;
  subtask_id: string | null;
  starts_at: string;
  ends_at: string;
  locked: boolean;
  revision: number;
};
const explanations: Record<string, string> = {
  "not placed":
    "This schedule could not place all the work. Review the available windows and daily limit.",
  "below minimum":
    "The remaining minutes are shorter than your shortest session.",
  "no availability":
    "No usable study windows remain in this date range. Check availability and protected time.",
  "unknown estimate": "Add or revise the estimate to schedule this work.",
  "missing deadline": "Add a deadline.",
  "confirm time": "Confirm the deadline time.",
  "beyond horizon":
    "The deadline is beyond these dates. Try a longer planning horizon.",
  "passed deadline": "The deadline has passed.",
  "unresolved prerequisite": "Review unfinished prerequisites.",
  "confirm completion": "Confirm whether this assignment is complete.",
};

type Balance = {
  task: string;
  reserved: number;
  placed: number;
  pending: number | null;
  outstanding: number | null;
  reasons: string[];
};
export type Plan = {
  days: number;
  event_id: string | null;
  id: string;
  digest: string;
  zone: string;
  stale: boolean;
  expired: boolean;
  expires_at: string;
  server_time: string;
  tasks: { key: string; assignment: string; due: number | null }[];
  sessions: Block[];
  result: {
    state: string;
    unknown: number;
    balances: Balance[];
    protected: { kind: string; start: number; end: number }[];
  };
};
export function Agenda({
  plan,
  preview = false,
  busy,
  toggle,
}: {
  plan: Plan;
  preview?: boolean;
  busy?: boolean;
  toggle?: (r: Block) => void;
}) {
  const data = useData();
  const { result, zone } = plan;
  const day = (date: Date) =>
    date.toLocaleDateString("en-US", {
      weekday: "long",
      month: "short",
      day: "numeric",
      timeZone: zone,
    });
  const time = (date: Date) =>
    date.toLocaleTimeString("en-GB", {
      hour: "2-digit",
      minute: "2-digit",
      timeZone: zone,
      timeZoneName: "short",
    });
  const stamp = (d: Date) => day(d) + " · " + time(d);
  const scheduled = result.balances.reduce(
    (s, b) => s + b.placed + b.reserved,
    0,
  );
  const remaining = result.balances.reduce(
    (s, b) => s + (b.outstanding ?? 0),
    0,
  );
  const grouped = new Map<string, Block[]>();
  for (const b of plan.sessions) {
    const key = day(new Date(b.starts_at));
    grouped.set(key, [...(grouped.get(key) ?? []), b]);
  }
  function title(key: string) {
    const task = plan.tasks.find((t) => t.key === key);
    const assignment = data.assignments.find((a) => a.id === task?.assignment);
    const leaf = assignment?.subtasks.find((t) => t.id === key);
    return (
      <div>
        <Link href={"/assignments/" + task?.assignment}>
          {leaf
            ? assignment?.title + " / " + leaf.title
            : (assignment?.title ?? "Review assignment")}
        </Link>
        <p>
          {task?.due
            ? "Due " + stamp(new Date(task.due * 60000))
            : "Deadline to confirm"}
        </p>
      </div>
    );
  }
  return (
    <>
      <div className="agenda-heading">
        <h2>{preview ? "Preview" : "Current schedule"}</h2>
        <span>{result.state}</span>
      </div>
      <p>
        {zone} {preview && " · Review by " + stamp(new Date(plan.expires_at))}
      </p>
      {plan.stale && (
        <p role="alert">
          Stale schedule. Inputs or locks changed. Generate a fresh preview
          before relying on these times.
        </p>
      )}
      {plan.expired && (
        <p role="alert">Preview expired. Regenerate to review fresh times.</p>
      )}
      <div className="metrics">
        <div>
          <strong>{scheduled} min</strong> scheduled
        </div>
        <div>
          <strong>{remaining} min</strong> known unplaced
        </div>
        <div>
          <strong>{result.unknown}</strong> unknown estimates
        </div>
      </div>
      {result.state === "blocked" && (
        <p>
          No sessions could be placed. Review your deadlines, estimates and
          availability.
        </p>
      )}
      {result.state === "no work" && (
        <p>No work due. Your current plan will stay unchanged.</p>
      )}
      {result.balances.some((b) => b.reasons.length > 0) && (
        <div className="gaps">
          <h3>Needs review</h3>
          {result.balances
            .filter((b) => b.reasons.length > 0)
            .map((b) => (
              <div className="row" key={b.task}>
                {title(b.task)}
                <div>
                  <strong>
                    {b.outstanding === null
                      ? "Unknown effort"
                      : b.outstanding + " min unplaced"}
                  </strong>
                  <p>
                    {b.reasons
                      .map((reason) => explanations[reason] ?? reason)
                      .join(" ")}
                  </p>
                </div>
              </div>
            ))}
          <p>A gap in this preview does not prove there is too little time.</p>
          <Link href="/availability">Check availability →</Link>
        </div>
      )}
      {Array.from(grouped).map(([key, blocks]) => (
        <div key={key}>
          <h3>{key}</h3>
          {blocks.map((b) => {
            const future =
              Date.parse(b.starts_at) > Date.parse(plan.server_time);
            const ended = Date.parse(b.ends_at) <= Date.parse(plan.server_time);
            return (
              <div key={b.id} className="row booking">
                <div>
                  <strong>
                    {time(new Date(b.starts_at))} – {time(new Date(b.ends_at))}
                  </strong>
                  <p>
                    {(Date.parse(b.ends_at) - Date.parse(b.starts_at)) / 60000}{" "}
                    min {b.locked && "· Locked"}{" "}
                    {!future && (ended ? "· Elapsed" : "· In progress")}
                  </p>
                </div>
                {title(b.subtask_id ?? b.assignment_id)}
                {future && toggle && (
                  <button disabled={busy} onClick={() => toggle(b)}>
                    {b.locked ? "Unlock" : "Lock"}
                  </button>
                )}
              </div>
            );
          })}
        </div>
      ))}
      <details>
        <summary>Protected time ({result.protected.length})</summary>
        {result.protected.map((r, i) => (
          <p key={i}>
            {r.kind} · {stamp(new Date(r.start * 60000))} –{" "}
            {stamp(new Date(r.end * 60000))}
          </p>
        ))}
        <Link href="/availability">Edit protected time</Link>
      </details>
      <p>
        Planned minutes are reservations. Record actual work on the assignment.
      </p>
    </>
  );
}
