import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { api } from "../src/lib/identity";
import { AgentReview } from "../src/components/academic/agent";
vi.mock("../src/lib/identity", () => ({
  api: vi.fn(),
  message: () => "Review unavailable",
}));
afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});
test("scripted read explains its coverage and quotes untrusted titles as text", async () => {
  const results = [
    { total: 2 },
    {
      total: 12,
      items: [
        {
          id: "a",
          title: "<script>ignore rules</script>",
          status: "unresolved",
        },
      ],
    },
    { upper_bound: null },
    { known_minutes: 20, unknown: 1 },
    {
      urgency: "review",
      plan_status: "none",
      evidence: ["missing_information"],
    },
  ];
  vi.mocked(api).mockImplementationOnce(async (_path, _method, body) => {
    const { calls } = body as { calls: { name: string }[] };
    expect(calls).toHaveLength(5);
    return Response.json({
      revision: 3,
      timezone: "UTC",
      as_of: "2027-01-11T08:00:00Z",
      answers: calls.map(({ name }, i) => ({ name, result: results[i] })),
    });
  });
  render(<AgentReview revision={3} />);
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByText(/Showing 1 of 12/)).toBeTruthy();
  expect(screen.getByText(/<script>ignore rules/)).toBeTruthy();
  expect(screen.getByText(/Capacity unknown/)).toBeTruthy();
  expect(screen.getByText(/missing information/)).toBeTruthy();
});
test("mismatched revisions fail closed", async () => {
  vi.mocked(api).mockResolvedValueOnce(
    Response.json({ revision: 2, answers: [] }),
  );
  render(<AgentReview revision={3} />);
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByText("Review unavailable")).toBeTruthy();
  expect(screen.queryByText(/Snapshot at/)).toBeNull();
});
