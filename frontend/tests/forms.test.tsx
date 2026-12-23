import { expect, test, vi, afterEach } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { TermForm } from "../src/components/academic/records";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
test("retry preserves the term and original creation key", async () => {
  const request = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ csrf: "test" }))
    .mockRejectedValueOnce(new TypeError("offline"))
    .mockResolvedValueOnce(Response.json({ csrf: "test" }))
    .mockResolvedValueOnce(Response.json({}));
  vi.stubGlobal("fetch", request);
  render(<TermForm />);
  const input = screen.getByLabelText("Term name") as HTMLInputElement;
  fireEvent.change(input, { target: { value: "Demo" } });
  const form = input.form!;
  fireEvent.submit(form);
  await screen.findByRole("alert");
  expect(input.value).toBe("Demo");
  fireEvent.submit(form);
  await vi.waitFor(() => expect(input.value).toBe(""));
  const keys = [1, 3].map((i) =>
    request.mock.calls[i][1].headers.get("Idempotency-Key"),
  );
  expect(keys[0]).toBeTruthy();
  expect(keys[0]).toEqual(keys[1]);
});

import { Workspace } from "../src/components/academic/shared";
import { Progress } from "../src/components/academic/progress";
import type { Assignment } from "../src/lib/academic";

test("splitting keeps actual minutes visible and mismatched balances require review", async () => {
  const a = {
    id: "a",
    revision: 1,
    estimate_mode: "whole",
    known_minutes: 180,
    actual_minutes: 120,
    unknown_count: 0,
    remaining_estimate_minutes: null,
    logs: [],
    subtasks: [],
  } as unknown as Assignment;
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(Response.json({ me: { timezone: "UTC" } })),
  );
  render(
    <Workspace>
      <Progress a={a} writable />
    </Workspace>,
  );
  fireEvent.click(await screen.findByText("Break into steps"));
  expect(
    screen.getByText(/Current · 120 min worked · 180 known/),
  ).toBeDefined();
  expect(
    (screen.getByLabelText("Accept revised balance") as HTMLInputElement)
      .required,
  ).toBe(true);
  fireEvent.change(screen.getByLabelText(/Step 1 minutes/), {
    target: { value: "60" },
  });
  fireEvent.change(screen.getByLabelText(/Step 2 minutes/), {
    target: { value: "120" },
  });
  expect(screen.queryByLabelText("Accept revised balance")).toBeNull();
  expect(
    (screen.getByLabelText(/Keep prior work/) as HTMLInputElement).required,
  ).toBe(true);
});
