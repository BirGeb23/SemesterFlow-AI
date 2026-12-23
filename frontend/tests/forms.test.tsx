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
