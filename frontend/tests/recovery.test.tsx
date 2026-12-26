import { test, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { Recovery, preference } from "../src/components/academic/recovery";
import type { Plan } from "../src/components/academic/agenda";
const { api } = vi.hoisted(() => ({ api: vi.fn() }));
vi.mock("../src/components/academic/shared", () => ({
  useData: () => ({ availability: { revision: 8 }, assignments: [] }),
}));
vi.mock("../src/lib/identity", () => ({
  api,
  message: () => "Unavailable",
  ApiFailure: Error,
}));
afterEach(() => {
  cleanup();
  api.mockReset();
});
test("explains the deadline trade-off and withholds uncertain ranking", () => {
  const options = [
    { prefixes: [0, 60], gap: 60 },
    { prefixes: [20, 20], gap: 20 },
  ] as Parameters<typeof preference>[0];
  expect(preference(options, false)).toContain("40 more");
  expect(preference(options, true)).toBe("");
});
test("requires consent and sends only exact choice", async () => {
  const event = {
    id: "e",
    base_id: "base",
    revision: 8,
    digest: "digest",
    expires_at: "2027-01-01T00:00Z",
    summary: {
      actual: 20,
      old: [],
      outside: [],
      reasons: [],
      minimum_shortage: 10,
      deadlines: [],
      records: [],
    },
    options: [
      {
        strategy: "routine",
        id: "o",
        partial: true,
        blocks: [],
        balances: [],
        placed: 50,
        fixed: 0,
        gap: 10,
      },
    ],
  };
  api
    .mockResolvedValueOnce({ json: async () => event })
    .mockRejectedValueOnce(new Error());
  render(<Recovery plan={{ id: "base", days: 2, zone: "UTC" } as Plan} />);
  fireEvent.click(screen.getByText("Review recovery"));
  fireEvent.click(screen.getByText("Compare recovery options"));
  const btn = await screen.findByText("Approve Preserve routine");
  expect(btn.hasAttribute("disabled")).toBe(true);
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(btn);
  await screen.findByRole("alert");
  expect(api.mock.calls[1].slice(0, 3)).toEqual([
    "recovery/e/apply",
    "POST",
    { digest: "digest", option_id: "o", acknowledge_partial: true },
  ]);
});
