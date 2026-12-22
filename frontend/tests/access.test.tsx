import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Access } from "../src/components/access";
import AccountPage from "../src/app/(identity)/account/page";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
test("sign in requests CSRF first and hides provider errors", async () => {
  const request = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ csrf: crypto.randomUUID() }))
    .mockResolvedValueOnce(
      Response.json({ detail: "private" }, { status: 401 }),
    );
  vi.stubGlobal("fetch", request);
  render(<Access register={false} />);
  fireEvent.submit(screen.getByRole("button").closest("form")!);
  expect(screen.getByText("Verifying…")).toBeDefined();
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Unable to verify",
  );
  expect(request.mock.calls.map((c) => c[0])).toEqual([
    "/api/v1/auth/csrf",
    "/api/v1/auth/login",
  ]);
});
test("protected page stays closed on unavailable service", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response(null, { status: 503 })),
  );
  render(<AccountPage />);
  expect(screen.getByRole("status").textContent).toContain("Checking");
  await screen.findByRole("alert");
  expect(screen.queryByText("Save preferences")).toBeNull();
});
test("inconsistent preferences are rejected before submitting", async () => {
  const request = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ id: "synthetic", timezone: "UTC" }))
    .mockResolvedValueOnce(
      Response.json({
        minimum_session_minutes: 25,
        preferred_session_minutes: 50,
        maximum_session_minutes: 90,
        break_minutes: 10,
        daily_limit_minutes: 240,
      }),
    );
  vi.stubGlobal("fetch", request);
  render(<AccountPage />);
  fireEvent.change(await screen.findByLabelText("Shortest session"), {
    target: { value: "75" },
  });
  fireEvent.click(screen.getByText("Save preferences"));
  expect((await screen.findByRole("alert")).textContent).toContain("in order");
  expect(request).toHaveBeenCalledTimes(2);
});
