"use client";
import { Proposals } from "@/components/academic/proposals";
import { Recovery, type Group } from "@/components/academic/recovery";
import { Risk } from "@/components/academic/risk";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useData, read } from "@/components/academic/shared";
import { api, ApiFailure, message } from "@/lib/identity";
import { Agenda, type Plan } from "@/components/academic/agenda";
import "./schedule.css";

function explain(error: unknown) {
  if (error instanceof ApiFailure && error.status === 401)
    location.replace("/login");
  return message(error);
}
export default function Schedule() {
  const { me, availability } = useData();
  const [group, setGroup] = useState<Group>();
  const [days, setDays] = useState(7),
    [current, setCurrent] = useState<Plan | null>(),
    [draft, setDraft] = useState<Plan | null>(null);
  const [notice, say] = useState(""),
    [error, report] = useState(""),
    [busy, wait] = useState(false),
    [ack, setAck] = useState(false);
  const attempt = useRef<{ identity: string; key: string } | null>(null);
  const draftId = draft?.id;
  useEffect(() => {
    if (busy) return;
    let live = true;
    async function refresh() {
      try {
        const [active, preview] = await Promise.all([
          read("schedules/current"),
          draftId ? read("schedules/" + draftId) : Promise.resolve(null),
        ]);
        if (live) {
          setCurrent(active);
          if (preview?.state === "draft") setDraft(preview);
        }
      } catch (err) {
        if (live) report(explain(err));
      }
    }
    void refresh();
    window.addEventListener("focus", refresh);
    const timer = setInterval(refresh, 30000);
    return () => {
      live = false;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [draftId, busy]);
  async function submit(path: string, body: object, success: string) {
    if (busy) return;
    wait(true);
    report("");
    say("");
    const identity = JSON.stringify([path, body]);
    if (attempt.current?.identity !== identity)
      attempt.current = { identity, key: crypto.randomUUID() };
    try {
      const response = await api(
        path,
        path.startsWith("study-sessions") ? "PATCH" : "POST",
        body,
        attempt.current.key,
      );
      attempt.current = null;
      if (path === "schedules/generate") setDraft(await response.json());
      else if (path.endsWith("/activate") || path.endsWith("/reject"))
        setDraft(null);
      setAck(false);
      say(success);
    } catch (err) {
      report(explain(err));
      if (err instanceof ApiFailure && err.status === 409)
        attempt.current = null;
    } finally {
      wait(false);
    }
  }
  const partial = draft?.result.state === "partial";
  return (
    <div className="schedule">
      <p className="kicker">Study schedule · {me.timezone}</p>
      <h1>Plan your study time</h1>
      <div className="planner panel">
        <label>
          Planning horizon
          <select
            value={days}
            disabled={busy}
            onChange={(e) => setDays(Number(e.target.value))}
          >
            {Array.from({ length: 14 }, (_, i) => (
              <option key={i} value={i + 1}>
                {i === 0 ? "Today" : i + 1 + " days including today"}
              </option>
            ))}
          </select>
        </label>
        <div>
          <strong>{me.daily_limit_minutes} min daily limit</strong>
          <p>{me.break_minutes} min required rest</p>
        </div>
        <button
          disabled={busy || current === undefined}
          onClick={() =>
            submit(
              "schedules/generate",
              { days },
              "Preview generated. Your active schedule is unchanged.",
            )
          }
        >
          {draft ? "Regenerate preview" : "Generate preview"}
        </button>
      </div>
      <p role="status">
        {busy
          ? "Saving…"
          : current === undefined && !error
            ? "Loading schedule…"
            : notice}
      </p>
      {error && (
        <p role="alert">
          {error}{" "}
          <button onClick={() => location.reload()}>Reload schedule</button>
        </p>
      )}
      {!busy && <Risk days={days} detail />}
      {!busy && current !== undefined && (
        <Proposals
          key={[days, availability.revision, current?.id].join("-")}
          days={days}
          revision={availability.revision}
          base={current?.id ?? null}
          onSchedule={(d) => {
            setDraft(d);
            setAck(false);
          }}
          onRecovery={setGroup}
        />
      )}
      {current && (
        <Recovery
          key={current.id + (group?.id ?? "")}
          initial={group?.base_id === current.id ? group : undefined}
          plan={current}
        />
      )}
      {draft && (
        <section aria-label="Schedule preview" className="preview">
          <Agenda plan={draft} preview />
          <div className="decision">
            <p>Review this proposal before replacing your current schedule.</p>
            {partial && (
              <label>
                <input
                  type="checkbox"
                  checked={ack}
                  onChange={(e) => setAck(e.target.checked)}
                />{" "}
                I accept that some work remains unresolved
              </label>
            )}
            <div className="actions">
              <button
                className="primary"
                disabled={
                  busy ||
                  draft.stale ||
                  draft.expired ||
                  (partial && !ack) ||
                  !draft.sessions.length
                }
                onClick={() =>
                  submit(
                    "schedules/" + draft.id + "/activate",
                    { digest: draft.digest, acknowledge_partial: ack },
                    "Schedule activated.",
                  )
                }
              >
                Activate schedule
              </button>
              <button
                disabled={busy}
                onClick={() =>
                  submit(
                    "schedules/" + draft.id + "/reject",
                    { digest: draft.digest },
                    "Preview rejected. Current schedule unchanged.",
                  )
                }
              >
                Reject preview
              </button>
            </div>
          </div>
        </section>
      )}
      {current ? (
        <section aria-label="Current schedule">
          <Agenda
            plan={current}
            busy={busy}
            toggle={(r) =>
              submit(
                "study-sessions/" + r.id,
                { locked: !r.locked, revision: r.revision },
                r.locked ? "Session unlocked." : "Session locked.",
              )
            }
          />
        </section>
      ) : (
        current === null && (
          <section className="hero">
            <h2>No active schedule yet</h2>
            <p>Generate a preview to see where study sessions fit.</p>
            <p>Only confirmed work logs count as progress.</p>
            <div className="actions">
              <Link href="/courses">Review coursework</Link>
              <Link href="/availability">Set availability</Link>
            </div>
          </section>
        )
      )}
    </div>
  );
}
