"use client";
import { useData } from "@/components/academic/shared";
import { TermForm, CourseForm, TermCard } from "@/components/academic/records";
export default function Courses() {
  const { terms } = useData();
  return (
    <>
      <h1>Courses & terms</h1>
      <div className="columns">
        <div>
          {!terms.length && (
            <section>
              <h2>Start with a term</h2>
              <p>
                Terms can overlap. Add a course to start recording assignments.
              </p>
            </section>
          )}
          {terms.map((t) => (
            <TermCard key={t.id + t.revision} term={t} />
          ))}
        </div>
        <div>
          <section>
            <h2>New term</h2>
            <TermForm />
          </section>
          <section>
            <h2>New course</h2>
            <CourseForm />
          </section>
        </div>
      </div>
    </>
  );
}
