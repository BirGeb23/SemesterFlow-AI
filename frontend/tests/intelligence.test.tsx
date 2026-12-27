import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Intelligence } from "@/components/academic/intelligence";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
test("preview submits text locally and edit revokes approval", async () => {
  const calls = vi.fn();
  for (const res of [
    Response.json({ id: "one" }),
    Response.json({
      request: { blocks: [{ line: 1, text: "[removed]" }] },
      digest: "demo",
    }),
    new Response(null, { status: 204 }),
  ]) {
    calls
      .mockResolvedValueOnce(Response.json({ csrf: "local" }))
      .mockResolvedValueOnce(res);
  }
  vi.stubGlobal("fetch", calls);
  render(<Intelligence course="synthetic" />);
  fireEvent.click(screen.getByText(/Review a syllabus/));
  const input = screen.getByLabelText("Paste syllabus");
  fireEvent.change(input, { target: { value: "a@example.test" } });
  fireEvent.click(screen.getByText("Preview disclosure"));
  const edit = await screen.findByText("Edit passages");
  expect(calls.mock.calls[3][1].body).toBe("a@example.test");
  expect(calls.mock.calls[3][1].headers.get("Content-Type")).toContain(
    "text/plain",
  );
  expect(calls).toHaveBeenCalledTimes(4);
  fireEvent.click(edit);
  expect(
    ((await screen.findByLabelText("Paste syllabus")) as HTMLTextAreaElement)
      .value,
  ).toBe("[removed]");
  expect(calls.mock.calls[5][1].method).toBe("DELETE");
  expect(calls.mock.calls.every(([url]) => url.startsWith("/api/v1/"))).toBe(
    true,
  );
  expect(screen.queryByText("Consent and simulate")).toBeNull();
});
