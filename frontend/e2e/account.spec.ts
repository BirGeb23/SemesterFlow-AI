import { randomUUID } from "node:crypto";
import { test, expect, type Page } from "@playwright/test";
import { webOrigin } from "./servers";

test.use({ trace: "off", screenshot: "off", video: "off" });

test("same-origin proxy enforces session and CSRF boundaries", async ({
  request,
}) => {
  const anonymous = await request.get("/account", { maxRedirects: 0 });
  expect(anonymous.status()).toBe(307);
  expect(new URL(anonymous.headers().location, webOrigin).pathname).toBe(
    "/login",
  );
  const csrf = await request.get("/api/v1/auth/csrf");
  expect(csrf.status()).toBe(200);
  expect((await request.get("/api/v1/me")).status()).toBe(401);
  const headers = {
    Origin: webOrigin,
    "X-CSRF-Token": (await csrf.json()).csrf,
  };
  expect(
    (
      await request.patch("/api/v1/me", {
        headers: { ...headers, Origin: "https://example.invalid" },
        data: { timezone: "UTC" },
      })
    ).status(),
  ).toBe(403);
  expect(
    (
      await request.patch("/api/v1/me", { headers, data: { timezone: "UTC" } })
    ).status(),
  ).toBe(401);
  expect(
    (
      await request.delete("/api/v1/me", {
        headers,
        data: { confirmation: "DELETE" },
      })
    ).status(),
  ).toBe(401);
});

test("protected account requires a session", async ({ page }) => {
  await page.goto("/account");
  await expect(page).toHaveURL("/login");
  await page
    .context()
    .addCookies([{ name: "sf_session", value: randomUUID(), url: webOrigin }]);
  await page.goto("/account");
  await expect(page).toHaveURL("/login");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

async function fillIdentity(page: Page, email: string, password: string) {
  await page.getByLabel("Test email").fill(email);
  // Avoid including the password in Playwright fill step titles.
  await page
    .locator('input[type="password"]')
    .evaluate((element: HTMLInputElement, value: string) => {
      element.value = value;
    }, password);
}

test("register, persist settings, sign out, sign in and permanently delete", async ({
  page,
}) => {
  const email = randomUUID() + "@example.test";
  const password = randomUUID();
  await page.setViewportSize({ width: 375, height: 750 });
  try {
    await page.goto("/register");
    await fillIdentity(page, email, password);
    await page.getByRole("button", { name: "Create account" }).press("Enter");
    await expect(page.getByLabel("Required break")).toHaveValue("10");
    await page.getByLabel("Required break").fill("15");
    await page.getByText("Save preferences").click();
    await expect(page.getByRole("status")).toHaveText("Preferences saved.");
    await page.getByLabel("IANA time zone").fill("Africa/Addis_Ababa");
    await page.getByText("Save time zone").click();
    await expect(page.getByRole("status")).toHaveText("Time zone saved.");
    await page.reload();
    await expect(page.getByLabel("Required break")).toHaveValue("15");
    await page.getByRole("button", { name: "Sign out", exact: true }).click();
    await expect(page).toHaveURL("/login");
    expect((await page.request.get("/api/v1/me")).status()).toBe(401);
    await fillIdentity(page, email, password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByLabel("IANA time zone")).toHaveValue(
      "Africa/Addis_Ababa",
    );
    await expect(page.getByLabel("Required break")).toHaveValue("15");
    await page.getByText("Delete account", { exact: true }).click();
    await fillIdentity(page, email, password);
    await page.getByLabel("Type DELETE").fill("DELETE");
    await page.getByText("Permanently delete account").click();
    await expect(page.getByRole("status")).toHaveText("Account deleted.");
    expect((await page.request.get("/api/v1/me")).status()).toBe(401);
  } catch (error) {
    // Best-effort cleanup of this test's own randomly generated account only.
    await page
      .evaluate(
        async (credentials) => {
          async function send(path: string, method: string, body: object) {
            const { csrf } = await (await fetch("/api/v1/auth/csrf")).json();
            return fetch("/api/v1/" + path, {
              method,
              headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrf,
              },
              body: JSON.stringify(body),
            });
          }
          if (
            (await send("auth/login", "POST", credentials)).ok &&
            (await send("auth/reauthenticate", "POST", credentials)).ok
          ) {
            await send("me", "DELETE", { confirmation: "DELETE" });
          }
        },
        { email, password },
      )
      .catch(() => undefined);
    throw error;
  }
});
