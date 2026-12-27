"use client";
import { Intelligence } from "@/components/academic/intelligence";
import { Progress } from "@/components/academic/progress";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useData, Actions } from "@/components/academic/shared";
import { AssignmentForm } from "@/components/academic/records";
import { due, active } from "@/lib/academic";
export default function AssignmentPage() {
  const { id } = useParams(),
    d = useData(),
    a = d.assignments.find((x) => x.id === id);
  if (!a)
    return (
      <Link href="/courses">Assignment unavailable. Return to courses</Link>
    );
  const course = d.courses.find((x) => x.id === a.course_id);
  return (
    <>
      <Link href={"/courses/" + a.course_id}>← {course?.title}</Link>
      <h1>{a.title}</h1>
      {!a.completed_at && active(d).assignments.includes(a) && (
        <Intelligence key={a.id} course={a.course_id} assignment={a} />
      )}
      <div className="columns">
        <div>
          <section className="hero">
            <h2>{due(a, d.me.timezone)}</h2>
            <p>
              {a.priority} priority · Initial estimate{" "}
              {a.initial_estimate_minutes ?? "unknown"}{" "}
              {a.initial_estimate_minutes && "min"}
            </p>
          </section>
          <Progress a={a} writable={active(d).assignments.includes(a)} />
        </div>
        <section key={a.revision}>
          <h2>Assignment details</h2>
          {!active(d).courses.includes(course!) ? (
            <p>Restore the term and course first.</p>
          ) : (
            <>
              {!a.archived_at && <AssignmentForm a={a} course={a.course_id} />}
              <Actions item={a} path={"assignments/" + id} />
            </>
          )}
        </section>
      </div>
    </>
  );
}
