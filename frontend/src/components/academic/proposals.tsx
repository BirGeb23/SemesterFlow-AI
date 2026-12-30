"use client";

import { useRef, useState } from "react";
import { api, ApiFailure, message } from "@/lib/identity";
import { read } from "./shared";
import type { Plan } from "./agenda";
import type { Group } from "./recovery";

type Tool = "generate_schedule" | "generate_recovery_plan";
type Receipt = {
  name: Tool;
  id: string;
  state: string;
  digest: string;
  expires_at: string;
};
type Intent = {
  operation: string;
  name: Tool;
  scope: { timezone: string; ticket: string };
  known: number;
  unknown: number;
  plan: string;
  evidence: string[];
};
type Props = {
  days: number;
  revision: number;
  base: string | null;
  onSchedule: (value: Plan) => void;
  onRecovery: (value: Group) => void;
};
const reasons = {
  missed: "Missed study time",
  availability: "Availability changed",
  deadline: "Deadline changed",
  effort: "Effort changed",
  multiple: "Several changes",
};

export function Proposals({
  days,
  revision,
  base,
  onSchedule,
  onRecovery,
}: Props) {
  const [reason, choose] = useState(base ? "missed" : "schedule");
  const [intent, setIntent] = useState<Intent>();
  const [recent, list] = useState<Receipt[]>([]);
  const [notice, say] = useState("");
  const [busy, wait] = useState(false);
  const [unknown, hold] = useState<Intent>();
  const lock = useRef(false);
  const schedule = reason === "schedule";
  async function run(fn: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    wait(true);
    say("");
    try {
      await fn();
    } catch (error) {
      say(message(error));
    } finally {
      lock.current = false;
      wait(false);
    }
  }
  async function inspect() {
    setIntent(undefined);
    const operation = crypto.randomUUID();
    const name = schedule ? "generate_schedule" : "generate_recovery_plan";
    const facts = await (
      await api("agent/mock", "POST", {
        days,
        revision,
        calls: [
          { name: "get_remaining_workload", args: {}, id: "work" },
          { name: "get_deadline_risks", args: {}, id: "risk" },
        ],
      })
    ).json();
    const scope = await (
      await api(
        "agent/proposal-scope",
        "POST",
        {
          revision,
          base_id: base,
          call: {
            name,
            id: "draft",
            args: schedule ? { days } : { days, reason },
          },
        },
        operation,
      )
    ).json();
    if (
      facts.revision !== revision ||
      facts.timezone !== scope.timezone ||
      facts.as_of.slice(0, 16) !== scope.context_minute?.slice(0, 16)
    )
      throw Error();
    const [work, risk] = facts.answers;
    setIntent({
      operation,
      name,
      scope,
      known: work.result.known_minutes,
      unknown: work.result.unknown,
      plan: risk.result.plan_status,
      evidence: risk.result.evidence,
    });
  }
  async function show(r: Receipt) {
    if (r.state === "decided" || r.state === "expired") {
      say("This draft is " + r.state + ". Reload for current records.");
      return;
    }
    const data = await read(
      (r.name === "generate_schedule" ? "schedules/" : "recovery/") + r.id,
    );
    if (
      data.digest !== r.digest ||
      data.receipt ||
      (data.state && data.state !== "draft")
    )
      throw Error();
    if (r.name === "generate_schedule") onSchedule(data);
    else onRecovery(data);
    say(
      "Review the draft below. Your active plan and logged work are unchanged.",
    );
  }
  async function reconcile(i: Intent) {
    hold(i);
    say("Outcome uncertain. Checking status without resubmitting…");
    for (const ms of [1000, 2000, 4000]) {
      await new Promise((resolve) => setTimeout(resolve, ms));
      try {
        const status = await (
          await api("agent/proposal-status", "POST", {
            name: i.name,
            operation: i.operation,
          })
        ).json();
        if (status.receipt) {
          hold(undefined);
          list([status.receipt]);
          await show(status.receipt);
          return;
        }
      } catch {
        continue;
      }
    }
    say("Outcome unknown. Check recent drafts before making a new request.");
  }
  async function request(i: Intent) {
    setIntent(undefined);
    let result;
    try {
      result = await (
        await api("agent/proposal-intents", "POST", i.scope, i.operation)
      ).json();
    } catch (error) {
      if (
        error instanceof ApiFailure &&
        [401, 403, 404, 409, 422, 429].includes(error.status)
      ) {
        say(
          "Draft unavailable. Refresh and review the scope. " + message(error),
        );
        return;
      }
      return reconcile(i);
    }
    if (!result.receipt) return reconcile(i);
    list([result.receipt]);
    await show(result.receipt);
  }
  return (
    <section className="panel" aria-label="Offline draft tools">
      <p className="kicker">Offline · Scripted draft tools</p>
      <h2>Review a draft request</h2>
      <p>
        Check the facts first. Creating a draft never changes your active plan
        or records progress.
      </p>
      {base && (
        <label>
          Draft type and reason
          <select
            disabled={busy || !!unknown}
            value={reason}
            onChange={(e) => {
              choose(e.target.value);
              setIntent(undefined);
              say("");
            }}
          >
            <option value="schedule">Study schedule</option>
            {Object.entries(reasons).map(([key, text]) => (
              <option key={key} value={key}>
                Recovery · {text}
              </option>
            ))}
          </select>
        </label>
      )}
      <div className="actions">
        <button disabled={busy || !!unknown} onClick={() => run(inspect)}>
          Check draft scope
        </button>
        <button
          disabled={busy}
          onClick={() =>
            run(async () => {
              const r = await read("agent/recent-drafts");
              list(r.drafts);
              say(
                r.drafts.length
                  ? "Select a draft to review."
                  : "No unexpired drafts found. An interrupted request may still be processing.",
              );
            })
          }
        >
          Find recent drafts
        </button>
      </div>
      {intent && (
        <>
          <p>
            {intent.known} known minutes remaining · {intent.unknown} unknown
            estimates · Plan evidence: {intent.plan} ·{" "}
            {intent.evidence.map((x) => x.replaceAll("_", " ")).join(", ")}
          </p>
          <p>
            {schedule
              ? "Study schedule"
              : "Recovery · " + reasons[reason as keyof typeof reasons]}{" "}
            · {days} {days === 1 ? "day" : "days"} including today ·{" "}
            {intent.scope.timezone} · Revision {revision} ·{" "}
            {base ? "Active plan " + base.slice(0, 8) : "No active plan"}
          </p>
          <p>
            Request within 60 seconds. Refresh if the planning minute changes.
          </p>
          <button disabled={busy} onClick={() => run(() => request(intent))}>
            {schedule ? "Create schedule draft" : "Create recovery drafts"}
          </button>
          <button disabled={busy} onClick={() => setIntent(undefined)}>
            Cancel request
          </button>
        </>
      )}
      <p role="status">{notice || (busy ? "Checking…" : "")}</p>
      {unknown && (
        <button disabled={busy} onClick={() => run(() => reconcile(unknown))}>
          Check request status
        </button>
      )}
      {recent.map((r) => (
        <div key={r.id}>
          <button disabled={busy} onClick={() => run(() => show(r))}>
            Review {r.name === "generate_schedule" ? "schedule" : "recovery"} ·{" "}
            {r.id.slice(0, 8)}
          </button>{" "}
          {r.state} · Expires {new Date(r.expires_at).toUTCString()}
        </div>
      ))}
    </section>
  );
}
