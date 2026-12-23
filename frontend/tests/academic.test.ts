import { it, expect } from "vitest";
import { deadline, due, type Assignment } from "../src/lib/academic";
it("keeps date-only work pending and rejects times without dates", () => {
  const f = new FormData();
  f.set("clock", "11:00");
  expect(() => deadline(f)).toThrow(/date/);
  f.delete("clock");
  f.set("day", "2027-01-01");
  expect(deadline(f)?.clock).toBeNull();
  expect(
    due({ pending_due_date: "2027-01-01" } as Assignment, "UTC"),
  ).toContain("Confirm time");
});
