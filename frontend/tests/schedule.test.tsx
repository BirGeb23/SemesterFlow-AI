import { test, vi, expect, afterEach } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import Schedule from "../src/app/(academic)/schedule/page";
import { Workspace } from "../src/components/academic/shared";

afterEach(() => {
  vi.unstubAllGlobals();
  cleanup();
});
function setup(state: string, expired = false) {
  const draft = {
    id: "draft",
    digest: "x",
    state: "draft",
    zone: "UTC",
    expired,
    expires_at: "2027-01-01T00:00Z",
    server_time: "2026-12-31T23:00Z",
    tasks: [],
    result: { state, unknown: 1, balances: [], protected: [] },
    sessions:
      state === "blocked"
        ? []
        : [
            {
              id: "b",
              assignment_id: "a",
              starts_at: "2027-01-01T01:00Z",
              ends_at: "2027-01-01T02:00Z",
              locked: false,
            },
          ],
  };
  const fetch = vi.fn(async (path: string) =>
    Response.json(
      path.endsWith("/workspace")
        ? {
            me: {
              timezone: "UTC",
              daily_limit_minutes: 240,
              break_minutes: 10,
            },
            assignments: [],
            availability: { revision: 1, rules: [], warnings: [] },
          }
        : path.endsWith("/current")
          ? null
          : path.endsWith("/csrf")
            ? { csrf: "fake" }
            : draft,
    ),
  );
  vi.stubGlobal("fetch", fetch);
  render(
    <Workspace>
      <Schedule />
    </Workspace>,
  );
  return fetch;
}
test("partial review requires acknowledgment and preserves current schedule", async () => {
  const request = setup("partial");
  await screen.findByText("No active schedule yet");
  expect(
    (screen.getByLabelText("Planning horizon") as HTMLSelectElement).value,
  ).toBe("7");
  fireEvent.click(screen.getByText("Generate preview"));
  const button = (await screen.findByText(
    "Activate schedule",
  )) as HTMLButtonElement;
  expect(button.disabled).toBe(true);
  fireEvent.click(screen.getByRole("checkbox"));
  expect(button.disabled).toBe(false);
  fireEvent.click(screen.getByText("Reject preview"));
  await screen.findByText("Preview rejected. Current schedule unchanged.");
  expect(request.mock.calls.some(([url]) => url.endsWith("/activate"))).toBe(
    false,
  );
});
test.each([
  ["blocked", false],
  ["complete", true],
] as const)(
  "cannot activate %s with missing work or expired review",
  async (state, expired) => {
    setup(state, expired);
    await screen.findByText("No active schedule yet");
    fireEvent.click(screen.getByText("Generate preview"));
    expect(
      ((await screen.findByText("Activate schedule")) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
    if (expired)
      expect(screen.getByRole("alert").textContent).toContain("expired");
  },
);
