"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import { api, message } from "@/lib/identity";
import type { Assignment } from "@/lib/academic";
import "./review.css";

type Deadline = {
  day: string;
  clock: string;
  zone: string;
  fold?: number | null;
};
type Item = {
  line: number;
  title: string;
  kind: string;
  quote: string;
  deadline?: Deadline;
  corrected: boolean;
  issue?: string;
  past?: boolean;
  existing?: { id: string; due: string | null };
};
type Step = {
  key: number;
  title: string;
  minutes: number | null;
  after: number[];
};
type Review = {
  expires?: string;
  id: string;
  digest: string;
  revision: number;
  slots: number;
  duplicate: boolean;
  items?: Item[];
  suggestions?: Step[];
  total: number;
  unknown: number;
  delta: number | null;
  previous: number | null;
  projected: number;
  corrected: boolean;
  operation: string;
};
type Preview = {
  expires?: string;
  request: { blocks: { line: number; text: string }[] };
  digest: string;
  slots: number;
};
function version(p: Review) {
  return { revision: p.revision, digest: p.digest };
}
function due(d?: Deadline) {
  return d
    ? [
        d.day,
        d.clock,
        d.zone,
        d.fold == null ? "" : d.fold ? "second occurrence" : "first occurrence",
      ].join(" ")
    : "Unresolved";
}
async function send<T>(
  path: string,
  body: object | string,
  method = "POST",
): Promise<T> {
  const res = await api(path, method, body, crypto.randomUUID());
  return res.status === 204 ? (undefined as T) : res.json();
}
export function Intelligence({
  course,
  assignment: a,
}: {
  course: string;
  assignment?: Assignment;
}) {
  const [text, setText] = useState(""),
    [route, setRoute] = useState(""),
    [preview, setPreview] = useState<Preview>(),
    [review, setReview] = useState<Review>(),
    [selected, select] = useState<number[]>([]),
    [dirty, setDirty] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  function show(p?: Review) {
    setDirty(false);
    setReview(p);
    select([]);
    setPreview(undefined);
    setText("");
  }
  const expiry = preview?.expires ?? review?.expires;
  useEffect(() => {
    if (!expiry) return;
    const timer = window.setTimeout(
      () => {
        setReview(undefined);
        select([]);
        setText("");
        setRoute("");
        setPreview(undefined);
        setError("Review expired. Start again.");
      },
      Math.max(0, Date.parse(expiry) - Date.now()),
    );
    return () => window.clearTimeout(timer);
  }, [expiry]);
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
    } catch (e) {
      setError(message(e) + " Check saved records before resubmitting.");
    } finally {
      setBusy(false);
    }
  }
  async function prepare() {
    if (route) {
      await send(route, {}, "DELETE");
      setRoute("");
    }
    const intent = await send<{ id: string }>("syllabus-imports", {
      course_id: course,
      assignment_id: a?.id,
    });
    const path = "syllabus-imports/" + intent.id;
    setRoute(path);
    setPreview(await send<Preview>(path + "/content", text, "PUT"));
    setText("");
  }
  async function cancel(edit = false) {
    if (route) await send(route, {}, "DELETE");
    else if (review)
      await send("ai-proposals/" + review.id + "/reject", version(review));
    setRoute("");
    show();
    if (edit)
      setText(preview?.request.blocks.map((b) => b.text).join("\n") ?? "");
  }
  async function assist(operation: string) {
    if (!a) return;
    if (route) {
      await send(route, {}, "DELETE");
      setRoute("");
    }
    show(
      await send("assignments/" + a.id + "/" + operation, {
        revision: a.revision,
        title: a.title,
        model: "gemini-3.5-flash-lite",
        prompt: "academic-1",
        consent: true,
      }),
    );
  }
  const p = review,
    base = "ai-proposals/" + p?.id;
  async function approve(revise_balance = false) {
    if (!p) return;
    const result = await send<{ remaining?: Review; records: unknown[] }>(
      base + "/confirm",
      { ...version(p), selected, revise_balance },
    );
    if (!result.remaining) {
      location.reload();
      return;
    }
    show(result.remaining);
    setNotice(
      "Saved " +
        result.records.length +
        " records. Review remaining items again. Reload to see saved work.",
    );
  }
  const chosen = p?.items?.filter((x) => selected.includes(x.line)) ?? [];
  return (
    <details className="intake">
      <summary>
        {a ? "Brief and effort suggestions" : "Review a syllabus"} · Offline
        simulation
      </summary>
      <p>
        Synthetic text only. Nothing leaves the local app. PDF disabled. Manual
        entry is always available.
      </p>
      {error && <p role="alert">{error}</p>}
      <p role="status">{busy ? "Working locally…" : notice}</p>
      <fieldset disabled={busy}>
        {!preview && !p && (
          <>
            <label>
              Paste {a ? "assignment brief" : "syllabus"}
              <textarea
                rows={5}
                autoComplete="off"
                spellCheck={false}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Essay due 2027-03-08 16:00 UTC"
              />
            </label>
            <p>
              One item per line. Up to 40 items, 60,000 characters and 64 KiB.
              Remove private details first.
            </p>
            <button disabled={!text.trim()} onClick={() => run(prepare)}>
              Preview disclosure
            </button>
            {a && a.estimate_mode === "whole" && (
              <section>
                <h3>Plan remaining work</h3>
                <p>
                  Only the assignment title “{a.title}” would be shared to
                  suggest steps or remaining effort. Simulated Gemini 3.5
                  Flash-Lite · academic-1. No brief or work logs included.
                </p>
                <button onClick={() => run(() => assist("decomposition"))}>
                  Simulate steps
                </button>
                <button onClick={() => run(() => assist("estimate"))}>
                  Simulate estimate
                </button>
              </section>
            )}
          </>
        )}
        {preview && (
          <>
            <h3>Disclosure preview</h3>
            <p>
              Check every line. Automatic redaction can miss sensitive details.
              Edit to remove irrelevant lines before consenting. This preview
              expires within 30 minutes. Simulated review excerpts expire within
              24 hours. Discard deletes the draft. Confirmed records keep their
              origin.
            </p>
            <pre>{JSON.stringify(preview.request, null, 2)}</pre>
            <button onClick={() => run(() => cancel(true))}>
              Edit passages
            </button>
            <button
              disabled={preview.request.blocks.length > 40}
              onClick={() =>
                run(async () =>
                  show(
                    await send(route + "/analyze", {
                      digest: preview.digest,
                      consent: true,
                      lines: preview.request.blocks.map((b) => b.line),
                    }),
                  ),
                )
              }
            >
              Consent and simulate
            </button>
            {preview.request.blocks.length > 40 && (
              <p role="alert">Reduce to 40 lines before review.</p>
            )}
          </>
        )}
        {p?.items && (
          <>
            <h3>Evidence review</h3>
            {p.duplicate && <p>Duplicate source in this course.</p>}
            <p>
              Milestones create separate assignments. Weights, requirements and
              brief evidence are for reference only. Review expires in 24 hours.
            </p>
            {p.items.map((x) => (
              <article key={x.line + "-" + p.revision}>
                <h4>
                  Line {x.line} · {x.kind} · {x.title}
                </h4>
                <blockquote>{x.quote}</blockquote>
                {["assignment", "milestone"].includes(x.kind) && (
                  <p>
                    {x.corrected ? "Student correction" : "Deadline"} ·{" "}
                    {due(x.deadline)}
                  </p>
                )}
                {x.past && <p>Past deadline · original date retained</p>}
                {x.issue ? (
                  <p>{x.issue}</p>
                ) : (
                  <label>
                    <input
                      type="checkbox"
                      checked={selected.includes(x.line)}
                      onChange={(e) =>
                        select(
                          e.target.checked
                            ? [...selected, x.line]
                            : selected.filter((i) => i !== x.line),
                        )
                      }
                    />{" "}
                    Select {x.title}
                  </label>
                )}
                {x.existing && (
                  <Link href={"/assignments/" + x.existing.id}>
                    Existing record · {x.existing.due ?? "No deadline"} · Edit
                    manually
                  </Link>
                )}
                {!a && ["assignment", "milestone"].includes(x.kind) && (
                  <details>
                    <summary>Correct line {x.line}</summary>
                    <form
                      onChange={() => setDirty(true)}
                      onSubmit={(e) => {
                        e.preventDefault();
                        const { title, day, clock, zone, fold } =
                          Object.fromEntries(new FormData(e.currentTarget));
                        void run(async () =>
                          show(
                            await send(
                              base + "/items/" + x.line,
                              {
                                ...version(p),
                                title,
                                deadline: {
                                  day,
                                  clock,
                                  zone,
                                  fold: fold ? Number(fold) : null,
                                },
                              },
                              "PATCH",
                            ),
                          ),
                        );
                      }}
                    >
                      <label>
                        Corrected title
                        <input name="title" required defaultValue={x.title} />
                      </label>
                      <label>
                        Calendar day
                        <input
                          name="day"
                          type="date"
                          required
                          defaultValue={x.deadline?.day}
                        />
                      </label>
                      <label>
                        Local clock
                        <input
                          name="clock"
                          type="time"
                          required
                          defaultValue={x.deadline?.clock}
                        />
                      </label>
                      <label>
                        IANA zone
                        <input
                          name="zone"
                          required
                          placeholder="UTC"
                          defaultValue={x.deadline?.zone}
                        />
                      </label>
                      <label>
                        Repeated time
                        <select
                          name="fold"
                          defaultValue={x.deadline?.fold ?? ""}
                        >
                          <option value="">Unspecified</option>
                          <option value="0">First</option>
                          <option value="1">Second</option>
                        </select>
                      </label>
                      <button>Save correction</button>
                    </form>
                  </details>
                )}
                <button
                  onClick={() =>
                    run(async () =>
                      show(
                        await send(
                          base + "/items/" + x.line,
                          { ...version(p), reject: true },
                          "PATCH",
                        ),
                      ),
                    )
                  }
                >
                  Reject line {x.line}
                </button>
              </article>
            ))}
            {dirty && (
              <p role="status">
                Save corrections or reject the edited line before confirming.
                Saving resets all unsaved edits and selections.
              </p>
            )}
            <h3>Create {chosen.length} assignments</h3>
            {chosen.map((x) => (
              <p key={x.line}>
                {x.title} · {due(x.deadline)} · normal priority · effort unknown
              </p>
            ))}
            <p>
              Left for review ·{" "}
              {p.items
                .filter((x) => !selected.includes(x.line))
                .map((x) => x.line)
                .join(", ") || "none"}
            </p>
            {!a && (
              <>
                <p>
                  Up to {Math.min(p.slots, 10)} this batch · {p.slots} active
                  task slots free
                </p>
                <button
                  disabled={
                    dirty ||
                    !chosen.length ||
                    chosen.length > Math.min(p.slots, 10)
                  }
                  onClick={() => run(() => approve())}
                >
                  Confirm selected assignments
                </button>
              </>
            )}
          </>
        )}
        {p?.suggestions && (
          <Effort
            key={p.id + p.revision}
            p={p}
            save={(rows) =>
              run(async () =>
                show(
                  await send(
                    base + "/steps",
                    { ...version(p), suggestions: rows },
                    "PATCH",
                  ),
                ),
              )
            }
            approve={() => run(() => approve(true))}
          />
        )}
        {(preview || p || route) && (
          <button onClick={() => run(() => cancel())}>Discard review</button>
        )}
      </fieldset>
    </details>
  );
}
function Effort({
  p,
  save,
  approve,
}: {
  p: Review;
  save: (rows: Step[]) => void;
  approve: () => void;
}) {
  const [rows, set] = useState(p.suggestions!),
    [ack, accept] = useState(false);
  const dirty = JSON.stringify(rows) !== JSON.stringify(p.suggestions);
  function change(i: number, values: Partial<Step>) {
    set(rows.map((s, j) => (j === i ? { ...s, ...values } : s)));
    accept(false);
  }
  return (
    <>
      <h3>{p.corrected ? "Edited" : "Generated"} remaining effort</h3>
      <p>
        Suggestions only. Exam duration is separate. Leave step minutes blank
        for unknown effort.
      </p>
      {rows.map((s, i) => (
        <article key={s.key}>
          {p.operation === "decomposition" && (
            <label>
              Step {s.key} outcome
              <input
                value={s.title}
                onChange={(e) => change(i, { title: e.target.value })}
              />
            </label>
          )}
          <label>
            Remaining minutes {s.key}
            <input
              type="number"
              min="1"
              value={s.minutes ?? ""}
              onChange={(e) =>
                change(i, {
                  minutes: e.target.value ? Number(e.target.value) : null,
                })
              }
            />
          </label>
          {p.operation === "decomposition" && (
            <>
              {rows.slice(0, i).map((t) => (
                <label key={t.key}>
                  <input
                    type="checkbox"
                    checked={s.after.includes(t.key)}
                    onChange={(e) =>
                      change(i, {
                        after: e.target.checked
                          ? [...s.after, t.key]
                          : s.after.filter((k) => k !== t.key),
                      })
                    }
                  />{" "}
                  Requires step {t.key}
                </label>
              ))}
              <button
                disabled={!i || s.after.includes(rows[i - 1]?.key)}
                onClick={() => {
                  const copy = [...rows];
                  copy.splice(i, 1);
                  copy.splice(i - 1, 0, s);
                  set(copy);
                  accept(false);
                }}
              >
                Move step {s.key} up
              </button>
              <button
                disabled={rows.length === 1}
                onClick={() => {
                  set(
                    rows
                      .filter((r) => r !== s)
                      .map((r) => ({
                        ...r,
                        after: r.after.filter((k) => k !== s.key),
                      })),
                  );
                  accept(false);
                }}
              >
                Remove step {s.key}
              </button>
            </>
          )}
        </article>
      ))}
      {dirty ? (
        <button onClick={() => save(rows)}>Recalculate balance</button>
      ) : (
        <>
          <p>
            Current {p.previous ?? "unknown"} min · Proposed {p.total} known min
            · {p.unknown} unknown · Difference {p.delta ?? "unknown"} min ·{" "}
            {p.projected}/100 active tasks
          </p>
          {p.delta !== 0 && (
            <label>
              <input
                type="checkbox"
                checked={ack}
                onChange={(e) => accept(e.target.checked)}
              />{" "}
              Accept revised remaining balance
            </label>
          )}
          <button
            disabled={p.projected > 100 || (p.delta !== 0 && !ack)}
            onClick={approve}
          >
            Confirm remaining work
          </button>
        </>
      )}
    </>
  );
}
