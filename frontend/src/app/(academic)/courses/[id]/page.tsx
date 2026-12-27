"use client";
import { Intelligence } from "@/components/academic/intelligence";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useData, Actions } from "@/components/academic/shared";
import {
  CourseForm,
  AssignmentForm,
  List,
} from "@/components/academic/records";
export default function CoursePage() {
  const { id } = useParams(),
    { courses, assignments, terms } = useData(),
    c = courses.find((x) => x.id === id);
  if (!c)
    return <Link href="/courses">Course unavailable. Return to courses</Link>;
  const t = terms.find((x) => x.id === c.term_id);
  return (
    <>
      <Link href="/courses">← {t?.title}</Link>
      <h1>{c.title}</h1>
      {!c.archived_at && !t?.archived_at && (
        <Intelligence key={c.id} course={c.id} />
      )}
      <div className="columns">
        <section>
          <h2>Assignments</h2>
          <List items={assignments.filter((x) => x.course_id === id)} />
        </section>
        <div>
          {!c.archived_at && !t?.archived_at && (
            <section>
              <h2>New assignment</h2>
              <AssignmentForm course={c.id} />
            </section>
          )}
          <section key={c.revision}>
            <h2>Course details</h2>
            {t?.archived_at ? (
              <p>Restore this term first.</p>
            ) : (
              <>
                {!c.archived_at && <CourseForm c={c} />}
                <Actions item={c} path={"courses/" + id} />
              </>
            )}
          </section>
        </div>
      </div>
    </>
  );
}
