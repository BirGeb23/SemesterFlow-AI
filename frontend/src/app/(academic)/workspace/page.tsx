"use client";
import { AgentReview } from "@/components/academic/agent";
import { Risk } from "@/components/academic/risk";
import Link from "next/link";
import { useState } from "react";
import { useData } from "@/components/academic/shared";
import { List } from "@/components/academic/records";
import { active, summary } from "@/lib/academic";
export default function Overview() {
  const d = useData(),
    { terms, courses, assignments } = active(d);
  const [term, setTerm] = useState(""),
    [course, setCourse] = useState("");
  const choices = courses.filter((c) => !term || c.term_id === term);
  const items = assignments
    .filter(
      (a) =>
        !a.completed_at &&
        choices.some((c) => c.id === a.course_id) &&
        (!course || course === a.course_id),
    )
    .sort(
      (a, b) =>
        (a.due_at ?? "z").localeCompare(b.due_at ?? "z") ||
        a.id.localeCompare(b.id),
    );
  return (
    <>
      <section className="hero">
        <p>Academic workspace</p>
        <h1>
          {items.length} open{" "}
          {items.length === 1 ? "assignment" : "assignments"}
        </h1>
        <p>{summary(items)}</p>
        <Link href="/courses">Manage courses →</Link>
        <Link className="block mt-3" href="/schedule">
          Review study schedule →
        </Link>
      </section>
      <Risk />
      <AgentReview
        key={d.availability.revision}
        revision={d.availability.revision}
      />
      <div className="columns">
        <section>
          <h2>Upcoming deadlines</h2>
          <List items={items.filter((i) => i.due_at)} />
          {items.some((i) => !i.due_at) && (
            <>
              <h2>Deadlines to confirm</h2>
              <List items={items.filter((i) => !i.due_at)} />
            </>
          )}
        </section>
        <section>
          <h2>Browse courses</h2>
          <label>
            Term
            <select
              value={term}
              onChange={(e) => {
                setTerm(e.target.value);
                setCourse("");
              }}
            >
              <option value="">All terms</option>
              {terms.map((t) => (
                <option value={t.id} key={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            Course
            <select value={course} onChange={(e) => setCourse(e.target.value)}>
              <option value="">All courses</option>
              {choices.map((c) => (
                <option value={c.id} key={c.id}>
                  {c.title}
                </option>
              ))}
            </select>
          </label>
          {choices.map((c) => (
            <div key={c.id} className="mt-4">
              <Link href={"/courses/" + c.id}>{c.title} →</Link>
            </div>
          ))}
        </section>
      </div>
    </>
  );
}
