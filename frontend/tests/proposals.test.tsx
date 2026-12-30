import { afterEach, test, expect, vi } from "vitest";
import {
  render,
  screen,
  cleanup,
  fireEvent,
  waitFor,
} from "@testing-library/react";
import { Proposals } from "../src/components/academic/proposals";
import { api } from "../src/lib/identity";
import { read } from "../src/components/academic/shared";
vi.mock("../src/lib/identity", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../src/lib/identity")>()),
  api: vi.fn(),
}));
vi.mock("../src/components/academic/shared", () => ({ read: vi.fn() }));
afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});
const session = {
  revision: 2,
  timezone: "UTC",
  as_of: "2027-01-11T11:00:00Z",
  answers: [
    { result: { known_minutes: 90, unknown: 1 } },
    { result: { plan_status: "stale", evidence: ["missing_information"] } },
  ],
};
const receipt = {
  id: "saved",
  digest: "reviewed",
  state: "ready",
  name: "generate_schedule",
  expires_at: "2027-01-11T11:30:00Z",
};
function setup(base: string | null = null) {
  const onSchedule = vi.fn(),
    onRecovery = vi.fn();
  render(
    <Proposals
      base={base}
      days={1}
      revision={2}
      onSchedule={onSchedule}
      onRecovery={onRecovery}
    />,
  );
  return { onSchedule, onRecovery };
}
async function inspect(base: string | null = null) {
  const handlers = setup(base);
  vi.mocked(api)
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(
      Response.json({
        timezone: "UTC",
        context_minute: session.as_of,
        ticket: "ticket",
      }),
    );
  fireEvent.click(screen.getByText("Check draft scope"));
  await screen.findByText(/90 known minutes/);
  return handlers;
}
test("no preview on mount", () => {
  setup();
  expect(api).not.toHaveBeenCalled();
});
test("scope shows uncertainty before intent", async () => {
  await inspect("base");
  expect(screen.getByText(/1 unknown estimates/).textContent).toContain(
    "stale",
  );
  expect(screen.getByText(/Revision 2/).textContent).toContain(
    "Missed study time",
  );
  expect(api).toHaveBeenCalledTimes(2);
});
test("cancellation does not generate", async () => {
  await inspect();
  fireEvent.click(screen.getByText("Cancel request"));
  expect(screen.queryByText("Create schedule draft")).toBeNull();
  expect(api).toHaveBeenCalledTimes(2);
});
test("changing reason discards old intent", async () => {
  await inspect("base");
  fireEvent.change(screen.getByRole("combobox"), {
    target: { value: "deadline" },
  });
  expect(screen.queryByText("Create recovery drafts")).toBeNull();
});
test("only open matching digest", async () => {
  const { onSchedule } = await inspect();
  vi.mocked(api).mockResolvedValueOnce(Response.json({ receipt }));
  vi.mocked(read).mockResolvedValueOnce({ digest: "changed" });
  fireEvent.click(screen.getByText("Create schedule draft"));
  await waitFor(() => expect(read).toHaveBeenCalled());
  expect(onSchedule).not.toHaveBeenCalled();
});
test("single explicit draft request and no approval", async () => {
  const { onSchedule } = await inspect();
  vi.mocked(api).mockResolvedValueOnce(Response.json({ receipt }));
  vi.mocked(read).mockResolvedValueOnce({
    digest: receipt.digest,
    state: "draft",
  });
  fireEvent.click(screen.getByText("Create schedule draft"));
  await waitFor(() => expect(onSchedule).toHaveBeenCalledOnce());
  expect(vi.mocked(api).mock.calls.map((c) => c[0])).toEqual([
    "agent/mock",
    "agent/proposal-scope",
    "agent/proposal-intents",
  ]);
  expect(vi.mocked(api).mock.calls[2][3]).toEqual(
    vi.mocked(api).mock.calls[1][3],
  );
});
test("recent recovery reopens without resubmission", async () => {
  const { onRecovery } = setup("base");
  vi.mocked(read)
    .mockResolvedValueOnce({
      drafts: [{ ...receipt, name: "generate_recovery_plan" }],
    })
    .mockResolvedValueOnce({ digest: receipt.digest });
  fireEvent.click(screen.getByText("Find recent drafts"));
  fireEvent.click(await screen.findByText(/Review recovery/));
  await waitFor(() => expect(onRecovery).toHaveBeenCalledOnce());
  expect(api).not.toHaveBeenCalled();
});
