"use client";
import { type Assignment, summary } from "@/lib/academic";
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
export function Controls({ a, path }: { a: Assignment; path: string }) {
  const revision = a.revision;
  return (
    <>
      {!a.completed_at && (
        <>
          <Editor
            path={path + "/work-logs"}
            label="Log work"
            values={(f) => ({
              revision,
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
        {writable && (
          <Controls key={a.revision} a={a} path={"assignments/" + a.id} />
        )}
      </section>
      <section>
        <h2>Work history</h2>
        {!a.logs.length && <p>No confirmed work yet.</p>}
        {a.logs.map((l) => (
          <article key={l.id + l.revision}>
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
