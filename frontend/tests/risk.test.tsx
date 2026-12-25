import { afterEach, expect, test, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  act,
} from "@testing-library/react";
import { Risk } from "../src/components/academic/risk";
const { read, workspace } = vi.hoisted(() => ({
  read: vi.fn(),
  workspace: { assignments: [] },
}));
vi.mock("../src/components/academic/shared", () => ({
  read,
  useData: () => workspace,
}));
afterEach(() => {
  cleanup();
  read.mockReset();
});
function report(margin: number, days = 7) {
  const urgency =
    margin < 0
      ? "critical"
      : margin < 25
        ? "high"
        : margin < 50
          ? "moderate"
          : "low";
  return {
    days,
    timezone: "UTC",
    assessed_at: "2027-01-11T08:00Z",
    next_assessment: "2027-01-11T08:01Z",
    records: [
      { task: "example", assignment: "example", minutes: 60, reasons: [] },
    ],
    known_minutes: 60,
    in_range_known: 60,
    unknown: 0,
    urgency,
    evidence: [],
    reasons: [],
    deadlines: [
      {
        due: "2027-01-11T15:00Z",
        remaining_minutes: 420,
        known: 60,
        capacity: 60 + margin,
        credit: 0,
        margin,
        urgency,
      },
    ],
  };
}
test.each([
  [24, "High"],
  [25, "Moderate"],
  [26, "Moderate"],
  [49, "Moderate"],
  [50, "Low"],
  [51, "Low"],
] as const)("renders server label at margin %i", async (margin, text) => {
  read.mockResolvedValue(report(margin));
  render(<Risk detail />);
  await screen.findByText(text);
  fireEvent.click(screen.getByText(/Deadline breakdown/));
  await screen.findByText("At most " + margin + " min spare");
});
test("a late older result cannot replace current evidence", async () => {
  let finish!: (value: unknown) => void;
  read
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    )
    .mockResolvedValue(report(50, 1));
  const view = render(<Risk />);
  expect(screen.getByRole("status").textContent).toContain("Checking");
  view.rerender(<Risk days={1} />);
  await screen.findByText("Low");
  await act(async () => {
    finish(report(-10));
  });
  screen.getByText("Low");
});
test("failed check has a retry and visible stale state", async () => {
  read.mockRejectedValueOnce(Error()).mockResolvedValue({
    ...report(30),
    reasons: ["stale_plan"],
    evidence: ["undetermined"],
  });
  render(<Risk />);
  fireEvent.click(await screen.findByText("Retry assessment"));
  await screen.findByText(/Current plan is stale/);
  screen.getByText(/Needs review/);
});
