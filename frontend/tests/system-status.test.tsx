import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { SystemStatus } from "../src/components/system-status";
import { apiBase } from "../src/lib/config";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

test("loading through retry to a valid health result", async () => {
  const request = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("network"))
    .mockResolvedValueOnce(
      Response.json({ status: "ok", service: "semesterflow-api" }),
    );
  vi.stubGlobal("fetch", request);
  render(<SystemStatus />);
  expect(screen.getByText("Checking connection")).toBeDefined();
  expect(screen.getByRole("button").hasAttribute("disabled")).toBe(true);
  await screen.findByText("Backend unavailable");
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  await screen.findByText("Connected");
  expect(request).toHaveBeenCalledTimes(2);
});

test.each([
  [
    Response.json({ status: "ok", service: "unrelated" }),
    "Unexpected response",
  ],
  [
    new Response("{", { headers: { "content-type": "application/json" } }),
    "Unexpected response",
  ],
  [new Response("error", { status: 503 }), "Backend unavailable"],
  [new Response("<html>"), "Unexpected response"],
] as const)("rejects a bad response %#", async (response, message) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
  render(<SystemStatus />);
  await screen.findByText(message);
});

test("stops waiting on timeout", async () => {
  const signal = AbortSignal.abort(new DOMException("timeout", "TimeoutError"));
  vi.spyOn(AbortSignal, "timeout").mockReturnValue(signal);
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(signal.reason));
  render(<SystemStatus />);
  await screen.findByText("Connection timed out");
  expect(AbortSignal.timeout).toHaveBeenCalledWith(5000);
});
test("normalizes the public base and rejects unexpected paths", () => {
  expect(apiBase("http://localhost:8000/api/v1/")).toBe(
    "http://localhost:8000/api/v1",
  );
  for (const value of [
    "",
    "ftp://localhost/api/v1",
    "https://example.org/other",
    "https://example.org/api/v1?debug=1",
  ])
    expect(() => apiBase(value)).toThrow();
});
