"use client";
import { useState } from "react";
import { api, message } from "@/lib/identity";

const tools = [
  "get_academic_records",
  "get_upcoming_deadlines",
  "get_available_time",
  "get_remaining_workload",
  "get_deadline_risks",
];
type Entry = {
  id: string;
  title: string;
  status: string;
  due_at: string | null;
};
type Answer<T> = { name: string; result: T };
type Review = {
  revision: number;
  as_of: string;
  timezone: string;
  answers: [
    Answer<{ total: number }>,
    Answer<{ items: Entry[]; total: number }>,
    Answer<{
      declared_minutes: number | null;
      longest_session: number | null;
      upper_bound: number | null;
      required_break: number;
    }>,
    Answer<{ known_minutes: number; unknown: number }>,
    Answer<{
      urgency: string;
      evidence: string[];
      minimum_shortage: number | null;
      plan_status: string;
    }>,
  ];
};

export function AgentReview({ revision }: { revision: number }) {
  const [report, set] = useState<Review>(),
    [status, show] = useState(""),
    [busy, wait] = useState(false);
  async function review() {
    wait(true);
    set(undefined);
    show("Checking open coursework…");
    try {
      const response = await api("agent/mock", "POST", {
        revision,
        days: 7,
        calls: tools.map((name, i) => ({ name, id: "read" + i, args: {} })),
      });
      const r: Review = await response.json();
      if (
        r.revision !== revision ||
        r.answers.length !== tools.length ||
        tools.some((name, i) => r.answers[i].name !== name)
      )
        throw Error();
      set(r);
      show("");
    } catch (e) {
      show(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <section aria-label="Offline tools" className="risk">
      <h2>Offline tools · Synthetic review</h2>
      <p>
        “I missed a study session. What’s due, how much work remains, and what’s
        at risk?”
      </p>
      <p>
        Scripted mock · No Gemini connection. Missing a session never counts as
        progress.
      </p>
      <button disabled={busy} onClick={review}>
        Run read-only check
      </button>
      <div role="status">
        {status}
        {report && report.revision === revision && <Summary r={report} />}
      </div>
    </section>
  );
}
function Summary({ r }: { r: Review }) {
  const [
    { result: records },
    { result: deadlines },
    { result: time },
    { result: work },
    { result: risk },
  ] = r.answers;
  const stamp = (date: string) =>
    new Date(date).toLocaleString("en-US", { timeZone: r.timezone });
  return (
    <>
      <p>
        Snapshot at {stamp(r.as_of)} ({r.timezone}) · Revision {r.revision}. Run
        again after changes.
      </p>
      <p>
        {records.total} academic records across active terms ·{" "}
        {work.known_minutes} known minutes remaining · {work.unknown} unknown
        estimates
      </p>
      <p>
        Overdue, next seven calendar days and unresolved · Showing{" "}
        {deadlines.items.length} of {deadlines.total}
      </p>
      <ul>
        {deadlines.items.map((x) => (
          <li key={x.id}>
            {x.title} · {x.status}
            {x.due_at && " · " + stamp(x.due_at)}
          </li>
        ))}
      </ul>
      {time.upper_bound === null ? (
        <p>Capacity unknown. Review availability and reservations.</p>
      ) : (
        <p>
          {time.declared_minutes} min declared · Longest open session{" "}
          {time.longest_session} min · Required break {time.required_break} min.
          Optimistic upper bound {time.upper_bound} min. Actual usable time may
          be lower.
        </p>
      )}
      <p>
        Risk level: {risk.urgency} · Plan: {risk.plan_status} ·{" "}
        {risk.evidence.map((x) => x.replaceAll("_", " ")).join(", ")}
        {risk.minimum_shortage
          ? " · At least " + risk.minimum_shortage + " min short by a deadline"
          : ""}
      </p>
    </>
  );
}
