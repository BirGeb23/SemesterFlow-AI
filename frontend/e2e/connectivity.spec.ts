import { test, expect } from "@playwright/test";
import { health, webOrigin } from "./servers";

test("renders the live API result and supports keyboard recheck", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  // Hold the first real request until the loading state has been observed.
  const pending = page.waitForRequest(health);
  const gate = Promise.withResolvers<void>();
  await page.route(
    health,
    async (route) => {
      await gate.promise;
      await route.continue();
    },
    { times: 1 },
  );
  const result = page.waitForResponse(
    (r) => r.url() === health && r.status() === 200,
  );
  try {
    await page.goto("/");
    await pending;
    await expect(page.getByRole("status")).toContainText("Checking connection");
    await expect(page.getByRole("button")).toBeDisabled();
  } finally {
    gate.resolve();
  }
  expect(await (await result).json()).toEqual({
    status: "ok",
    service: "semesterflow-api",
  });
  await expect(page.getByRole("status")).toContainText("Connected");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Check again" })).toBeFocused();
  const retry = page.waitForResponse(
    (r) => r.url() === health && r.status() === 200,
  );
  await page.keyboard.press("Enter");
  await retry;
  await expect(page.getByRole("status")).toContainText("Connected");
  expect(errors).toEqual([]);
});

test("mobile failure, then retry against live FastAPI", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 720 });
  await page.route(health, (route) => route.abort("connectionrefused"));
  await page.goto("/");
  await expect(page.getByRole("status")).toContainText("Backend unavailable");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await page.unroute(health);
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByRole("status")).toContainText("Connected");
});

test("local servers expose the expected public contract", async ({
  request,
}) => {
  const web = await request.get("/");
  expect(web.status()).toBe(200);
  expect(await web.text()).toContain("System status");
  const api = await request.get(health, {
    headers: { Origin: webOrigin },
  });
  expect(api.status()).toBe(200);
  expect(api.headers()["access-control-allow-origin"]).toBe(webOrigin);
  expect(await api.json()).toEqual({
    status: "ok",
    service: "semesterflow-api",
  });
});
