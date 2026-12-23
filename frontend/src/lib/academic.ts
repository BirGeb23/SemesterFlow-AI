export type Item = {
  id: string;
  revision: number;
  title: string;
  archived_at: string | null;
};
export type Term = Item & { starts_on: string; ends_on: string };
export type Course = Item & { term_id: string; code: string | null };
export type Effort = {
  known_minutes: number;
  unknown_count: number;
  actual_minutes: number;
};
export type Log = {
  subtask_id: string | null;
  id: string;
  revision: number;
  worked_at: string;
  actual_minutes: number;
};
export type Assignment = Item &
  Effort & {
    logs: Log[];
    subtasks: Step[];
    estimate_mode: "whole" | "steps";
    review_required?: boolean;
    remaining_estimate_minutes: number | null;
    course_id: string;
    priority: string;
    initial_estimate_minutes: number | null;
    due_at: string | null;
    due_zone: string | null;
    pending_due_date: string | null;
    completed_at: string | null;
  };
export type Data = {
  me: {
    id: string;
    timezone: string;
    daily_limit_minutes: number;
    break_minutes: number;
  };
  availability: { revision: number; rules: Rule[]; warnings: string[] };
  commitments: Commitment[];
  terms: Term[];
  courses: Course[];
  assignments: Assignment[];
};
export function due(a: Assignment, zone: string) {
  if (!a.due_at)
    return a.pending_due_date
      ? a.pending_due_date + " · Confirm time"
      : "No deadline";
  return (
    new Date(a.due_at).toLocaleString("en-US", {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: zone,
    }) +
    " · " +
    zone
  );
}
export function deadline(f: FormData) {
  if (!f.get("day")) {
    if (f.get("clock")) throw new Error("Enter a date for this time.");
    return null;
  }
  return {
    day: f.get("day"),
    clock: f.get("clock") || null,
    zone: f.get("zone"),
    fold: f.get("fold") ? Number(f.get("fold")) : null,
  };
}
export function active(d: Data) {
  const terms = d.terms.filter((t) => !t.archived_at);
  const courses = d.courses.filter(
    (c) => !c.archived_at && terms.some((t) => t.id === c.term_id),
  );
  const assignments = d.assignments.filter(
    (a) => !a.archived_at && courses.some((c) => c.id === a.course_id),
  );
  return { terms, courses, assignments };
}
export function summary(
  items: Pick<Effort, "known_minutes" | "unknown_count">[],
) {
  const known = items.reduce((n, i) => n + i.known_minutes, 0);
  const missing = items.reduce((n, i) => n + i.unknown_count, 0);
  return (
    known +
    " known min remaining · " +
    missing +
    " unknown " +
    (missing === 1 ? "estimate" : "estimates")
  );
}

export type Step = Item &
  Effort & {
    initial_estimate_minutes: number | null;
    completed_at: string | null;
    display_order: number;
    prerequisites: string[];
  };

export type Rule = {
  id: string;
  revision: number;
  weekday: number;
  kind: string;
  zone: string;
  local_start: string;
  local_end: string;
  ends_next_day: boolean;
  effective_from: string;
  effective_until: string | null;
};
export type Commitment = {
  id: string;
  revision: number;
  kind: string;
  zone: string;
  starts_at: string;
  ends_at: string;
};
