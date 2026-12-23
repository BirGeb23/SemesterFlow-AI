"use client";
import { useState } from "react";
import { Actions, Title } from "./shared";
import { type Step, type Assignment, summary } from "@/lib/academic";
import { Editor, useData } from "./shared";
export function Minutes({ label, value }: { label: string; value?: number }) {
  return (
    <label>
      {label}
      <input
        type="number"
        min={1}
        max={10000000}
        name="minutes"
        required
        defaultValue={value}
      />
    </label>
  );
}
export function Controls({
  a,
  path,
  parent,
}: {
  a: Assignment | Step;
  path: string;
  parent?: Assignment;
}) {
  const revision = a.revision;
  return (
    <>
      {!a.completed_at && (
        <>
          <Editor
            path={(parent ? "assignments/" + parent.id : path) + "/work-logs"}
            label="Log work"
            values={(f) => ({
              revision: parent?.revision ?? revision,
              subtask_id: parent ? a.id : undefined,
              actual_minutes: Number(f.get("minutes")),
            })}
          >
            <Minutes label="Confirmed minutes worked" />
          </Editor>
          <Editor
            method="PATCH"
            path={path}
            label="Mark complete"
            values={() => ({ revision, completed: true })}
          />
        </>
      )}
      <Editor
        path={path}
        method="PATCH"
        label={a.completed_at ? "Reopen" : "Revise remaining"}
        values={(f) => ({
          revision,
          remaining_estimate_minutes: Number(f.get("minutes")),
          ...(a.completed_at ? { completed: false } : {}),
        })}
      >
        <Minutes label="New remaining minutes" />
      </Editor>
    </>
  );
}
export function Progress({
  a,
  writable,
}: {
  a: Assignment;
  writable: boolean;
}) {
  const { me } = useData();
  return (
    <>
      <section>
        <h2>{a.completed_at ? "Completed" : "Progress"}</h2>
        <p>{a.actual_minutes} min worked</p>
        <p>{summary([a])}</p>
        {a.remaining_estimate_minutes !== null && (
          <p>Last revised budget · {a.remaining_estimate_minutes} min</p>
        )}
        {a.unknown_count > 0 && (
          <p>Confirm remaining effort or mark finished work complete.</p>
        )}
        {writable && a.estimate_mode === "whole" && (
          <Controls key={a.revision} a={a} path={"assignments/" + a.id} />
        )}
      </section>
      <Steps a={a} key={a.revision} writable={writable} />
      <section>
        <h2>Work history</h2>
        {!a.logs.length && <p>No confirmed work yet.</p>}
        {a.logs.map((l) => (
          <article key={l.id + l.revision}>
            <p>
              {a.subtasks.find((s) => s.id === l.subtask_id)?.title ??
                "Whole assignment"}
            </p>
            <strong>{l.actual_minutes} min</strong> ·{" "}
            {new Date(l.worked_at).toLocaleString("en-US", {
              timeZone: me.timezone,
            })}
            {writable && (
              <details>
                <summary>Correct log</summary>
                <Editor
                  method="PATCH"
                  path={"work-logs/" + l.id}
                  label="Save correction"
                  values={(f) => ({
                    revision: l.revision,
                    actual_minutes: Number(f.get("minutes")),
                  })}
                >
                  <Minutes label="Corrected minutes" value={l.actual_minutes} />
                </Editor>
              </details>
            )}
          </article>
        ))}
      </section>
    </>
  );
}
function Steps({ a, writable }: { a: Assignment; writable: boolean }) {
  const split = a.estimate_mode === "steps",
    path = "assignments/" + a.id;
  const [estimates, set] = useState<string[]>(split ? [""] : ["", ""]);
  const total = estimates.reduce((n, i) => n + Number(i), 0);
  const missing = estimates.filter((i) => !i).length;
  const revise =
    !split && (missing > 0 || a.unknown_count > 0 || a.known_minutes !== total);
  const open = writable && !a.completed_at;
  return (
    <section>
      <h2>Subtasks</h2>
      {split && writable && (a.completed_at || a.review_required) && (
        <>
          <p>
            {a.completed_at
              ? "Reopen this assignment before restoring or reopening a step."
              : "Review the assignment. No active steps remain unfinished."}
          </p>
          <Editor
            path={path}
            method="PATCH"
            label={
              a.completed_at
                ? "Reopen assignment"
                : "Confirm assignment complete"
            }
            values={() => ({
              revision: a.revision,
              completed: !a.completed_at,
            })}
          />
        </>
      )}
      {a.subtasks.map((s) => (
        <StepCard key={s.id} s={s} a={a} open={open} />
      ))}
      {!a.subtasks.length && <p>No steps yet.</p>}
      {open && (
        <details>
          <summary>{split ? "Add a step" : "Break into steps"}</summary>
          <Editor
            path={path + "/subtasks"}
            label={split ? "Add subtask" : "Confirm split"}
            values={(f) => ({
              revision: a.revision,
              confirmed: f.has("confirm"),
              revise_balance: f.has("revise"),
              steps: estimates.map((value, i) => ({
                title: f.get("title" + i),
                initial_estimate_minutes: Number(value) || null,
              })),
            })}
          >
            {estimates.map((value, i) => (
              <div key={i}>
                <label>
                  Step {i + 1} name
                  <input required maxLength={200} name={"title" + i} />
                </label>
                <label>
                  Step {i + 1} minutes (optional)
                  <input
                    type="number"
                    min={1}
                    max={10000000}
                    value={value}
                    onChange={(e) =>
                      set(
                        estimates.map((v, k) => (i === k ? e.target.value : v)),
                      )
                    }
                  />
                </label>
              </div>
            ))}
            <div className="actions">
              {estimates.length < 32 && (
                <button type="button" onClick={() => set([...estimates, ""])}>
                  Another step
                </button>
              )}
              {estimates.length > 1 && (
                <button
                  type="button"
                  onClick={() => set(estimates.slice(0, -1))}
                >
                  Remove last
                </button>
              )}
            </div>
            <p>
              Current · {a.actual_minutes} min worked · {summary([a])}
            </p>
            <p>
              Proposed steps · {total} known min · {missing} unknown
            </p>
            {revise && (
              <label>
                <input required type="checkbox" name="revise" /> Accept revised
                balance
              </label>
            )}
            <label>
              <input required type="checkbox" name="confirm" /> Keep prior work
              and count remaining effort from subtasks only
            </label>
          </Editor>
        </details>
      )}
    </section>
  );
}
function StepCard({ a, s, open }: { a: Assignment; s: Step; open: boolean }) {
  const path = "subtasks/" + s.id,
    revision = s.revision;
  const choices = a.subtasks.filter((x) => x.id !== s.id && !x.archived_at);
  return (
    <article aria-label={s.title}>
      <h2>{s.title}</h2>
      <p>
        {s.archived_at ? "Archived" : s.completed_at ? "Complete" : "Open"} ·
        Initial estimate {s.initial_estimate_minutes ?? "unknown"} ·{" "}
        {s.actual_minutes} min worked
      </p>
      <p>{summary([s])}</p>
      {s.prerequisites.length > 0 && (
        <p>
          Requires{" "}
          {choices
            .filter((c) => s.prerequisites.includes(c.id))
            .map((c) => c.title)
            .join(", ")}
        </p>
      )}
      {open && (
        <>
          {!s.archived_at && (
            <>
              <Controls a={s} path={path} parent={a} />
              <details>
                <summary>Edit step & prerequisites</summary>
                <Editor
                  path={path}
                  method="PATCH"
                  label="Save step"
                  values={(f) => ({
                    revision,
                    title: f.get("title"),
                    display_order: Number(f.get("order")),
                  })}
                >
                  <Title label="Step name" item={s} />
                  <label>
                    Display order
                    <input
                      name="order"
                      type="number"
                      min={0}
                      required
                      defaultValue={s.display_order}
                    />
                  </label>
                </Editor>
                {choices.length > 0 && (
                  <Editor
                    path={path + "/dependencies"}
                    method="PUT"
                    label="Save prerequisites"
                    values={(f) => ({
                      revision,
                      prerequisites: f.getAll("required"),
                    })}
                  >
                    {choices.map((c) => (
                      <label key={c.id}>
                        <input
                          name="required"
                          value={c.id}
                          type="checkbox"
                          defaultChecked={s.prerequisites.includes(c.id)}
                        />{" "}
                        Requires {c.title}
                      </label>
                    ))}
                  </Editor>
                )}
              </details>
            </>
          )}
          <Actions
            path={path}
            item={s}
            ack={!s.completed_at && !s.archived_at}
          />
        </>
      )}
    </article>
  );
}
