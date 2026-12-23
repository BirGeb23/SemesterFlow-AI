"use client";
import { useState } from "react";
import {
  type Assignment,
  type Term,
  type Course,
  deadline,
  due,
  active,
} from "@/lib/academic";
import { Editor, Title, Actions, useData } from "./shared";
export function TermForm({ t }: { t?: Term }) {
  return (
    <Editor
      label={t ? "Save term" : "Add term"}
      path={t ? "terms/" + t.id : "terms"}
      method={t ? "PATCH" : "POST"}
      values={(f) => ({ ...Object.fromEntries(f), revision: t?.revision })}
    >
      <Title label="Term name" item={t} />
      <label>
        Starts
        <input
          type="date"
          required
          name="starts_on"
          defaultValue={t?.starts_on}
        />
      </label>
      <label>
        Ends
        <input type="date" required name="ends_on" defaultValue={t?.ends_on} />
      </label>
    </Editor>
  );
}
export function CourseForm({ c }: { c?: Course }) {
  const { terms } = active(useData());
  if (!terms.length) return <p>Add or restore a term first.</p>;
  return (
    <Editor
      label={c ? "Save course" : "Add course"}
      path={c ? "courses/" + c.id : "courses"}
      method={c ? "PATCH" : "POST"}
      values={(f) => ({ ...Object.fromEntries(f), revision: c?.revision })}
    >
      {!c && (
        <label>
          Term
          <select name="term_id">
            {terms.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </select>
        </label>
      )}
      <Title label="Course name" item={c} />
      <label>
        Course code (optional)
        <input name="code" maxLength={40} defaultValue={c?.code ?? ""} />
      </label>
    </Editor>
  );
}
export function AssignmentForm({
  a,
  course,
}: {
  a?: Assignment;
  course: string;
}) {
  const { me } = useData();
  const [replace, toggle] = useState(false);
  return (
    <Editor
      path={a ? "assignments/" + a.id : "assignments"}
      method={a ? "PATCH" : "POST"}
      label={a ? "Save assignment" : "Add assignment"}
      values={(f) => ({
        title: f.get("title"),
        priority: f.get("priority"),
        ...(a
          ? { revision: a.revision }
          : {
              course_id: course,
              initial_estimate_minutes: Number(f.get("estimate")) || null,
            }),
        ...(!a || replace ? { deadline: deadline(f) } : {}),
      })}
    >
      <Title label="Assignment name" item={a} />
      <label>
        Priority
        <select name="priority" defaultValue={a?.priority ?? "normal"}>
          {["low", "normal", "high"].map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
      </label>
      {!a && (
        <label>
          Initial estimate (minutes, optional)
          <input name="estimate" type="number" min={1} max={10000000} />
        </label>
      )}
      {a && (
        <label>
          <input
            type="checkbox"
            checked={replace}
            onChange={(e) => toggle(e.target.checked)}
          />{" "}
          Replace deadline (leave date blank to clear)
        </label>
      )}
      {(!a || replace) && (
        <>
          <label>
            Due date
            <input
              type="date"
              name="day"
              defaultValue={a?.pending_due_date ?? ""}
            />
          </label>
          <label>
            Due time (leave blank to confirm later)
            <input type="time" name="clock" />
          </label>
          <label>
            IANA time zone
            <input
              name="zone"
              required
              defaultValue={a?.due_zone ?? me.timezone}
            />
          </label>
          <label>
            Repeated hour
            <select name="fold">
              <option value="">Ask if ambiguous</option>
              <option value="0">First occurrence</option>
              <option value="1">Second occurrence</option>
            </select>
          </label>
        </>
      )}
    </Editor>
  );
}
export function List({ items }: { items: Assignment[] }) {
  const { me, courses } = useData();
  return items.length ? (
    items.map((a) => (
      <div className="row" key={a.id}>
        <div>
          <a href={"/assignments/" + a.id}>{a.title}</a>
          <p>
            {courses.find((c) => c.id === a.course_id)?.title} · {a.priority}{" "}
            priority{" "}
            {a.archived_at ? "· Archived" : a.completed_at ? "· Complete" : ""}
          </p>
        </div>
        <small>{due(a, me.timezone)}</small>
      </div>
    ))
  ) : (
    <p>No assignments here yet.</p>
  );
}
export function TermCard({ term: t }: { term: Term }) {
  const { courses } = useData();
  return (
    <section>
      <h2>
        {t.title} {t.archived_at && "· Archived"}
      </h2>
      <p>
        {t.starts_on} – {t.ends_on}
      </p>
      {!t.archived_at && (
        <details>
          <summary>Edit term</summary>
          <TermForm t={t} />
        </details>
      )}
      <Actions item={t} path={"terms/" + t.id} />
      {courses
        .filter((c) => c.term_id === t.id)
        .map((c) => (
          <div className="row" key={c.id}>
            <a href={"/courses/" + c.id}>
              {c.title} {c.code}
            </a>
            {c.archived_at && "Archived"}
          </div>
        ))}
    </section>
  );
}
