import { randomUUID } from "node:crypto";
import { test, expect, type Page } from "@playwright/test";
import { webOrigin } from "./servers";
test.use({ trace: "off", video: "off", screenshot: "off" });

async function student(page: Page, run: () => Promise<void>) {
  const credentials = {
    email: randomUUID() + "@example.test",
    password: randomUUID(),
  };
  await page.goto(webOrigin + "/login");
  async function send(path: string, method: string, body: object) {
    return page.evaluate(
      async ({ path, method, body }) => {
        const { csrf } = await (await fetch("/api/v1/auth/csrf")).json();
        return (
          await fetch("/api/v1/" + path, {
            method,
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": csrf,
            },
            body: JSON.stringify(body),
          })
        ).status;
      },
      { path, method, body },
    );
  }
  expect(await send("auth/register", "POST", credentials)).toBe(201);
  try {
    await run();
  } finally {
    expect(await send("auth/reauthenticate", "POST", credentials)).toBe(204);
    expect(await send("me", "DELETE", { confirmation: "DELETE" })).toBe(204);
  }
}
async function assignment(p: Page) {
  await p.goto("/courses");
  await p.getByLabel("Term name").fill("Spring");
  await p.getByLabel("Starts").fill("2027-01-01");
  await p.getByLabel("Ends").fill("2027-06-30");
  await p.getByRole("button", { name: "Add term" }).click();
  await p.getByLabel("Course name").fill("Design");
  await p.getByRole("button", { name: "Add course" }).click();
  await p.getByRole("link", { name: "Design" }).click();
  await p.getByLabel("Assignment name").fill("Portfolio");
  await p.getByLabel("Initial estimate").fill("180");
  await p.getByLabel("Due date").fill("2027-05-01");
  await p.getByLabel("Due time").fill("13:00");
  await p.getByRole("button", { name: "Add assignment" }).click();
  await p.getByRole("link", { name: "Portfolio" }).click();
  await expect(
    p.getByText(/^180 known min remaining · 0 unknown estimates$/),
  ).toBeVisible();
}
async function partial(p: Page) {
  await assignment(p);
  await p.getByLabel("Confirmed minutes worked").fill("30");
  await p.getByRole("button", { name: "Log work" }).click();
  await expect(
    p.getByText(/^150 known min remaining · 0 unknown estimates$/),
  ).toBeVisible();
}
test("term through confirmed partial progress and reload", async ({
  page: p,
}) => {
  await student(p, async () => {
    await partial(p);
    await p.reload();
    await expect(p.getByText("30 min worked", { exact: true })).toBeVisible();
    await p.getByRole("link", { name: "Workspace", exact: true }).click();
    await expect(
      p.getByText(/^150 known min remaining · 0 unknown estimates$/),
    ).toBeVisible();
    await expect(p.getByRole("link", { name: "Portfolio" })).toBeVisible();
  });
});
test("correct, re-estimate, split and explicitly finish", async ({
  page: p,
}) => {
  await student(p, async () => {
    await partial(p);
    await p.getByText("Correct log").click();
    await p.getByLabel("Corrected minutes").fill("20");
    await p.getByText("Save correction").click();
    await expect(
      p.getByText(/^160 known min remaining · 0 unknown estimates$/),
    ).toBeVisible();
    await p.getByLabel("New remaining minutes").fill("120");
    await p.getByText("Revise remaining").click();
    await expect(
      p.getByText(/^120 known min remaining · 0 unknown estimates$/),
    ).toBeVisible();
    await p.getByText("Break into steps").click();
    for (const [index, title] of ["Read", "Write"].entries()) {
      await p.getByLabel("Step " + (index + 1) + " name").fill(title);
      await p.getByLabel("Step " + (index + 1) + " minutes").fill("60");
    }
    await p.getByLabel("Keep prior work").check();
    await p.getByText("Confirm split").click();
    for (const title of ["Read", "Write"]) {
      const step = p.getByRole("article", { name: title });
      await step.getByRole("button", { name: "Mark complete" }).click();
      await expect(step.getByText(/^Complete ·/)).toBeVisible();
    }
    await p.getByText("Confirm assignment complete").click();
    await expect(p.getByRole("heading", { name: "Completed" })).toBeVisible();
    await expect(p.getByText("20 min worked", { exact: true })).toBeVisible();
  });
});
test("isolated contexts, archive, restore and safe deletion", async ({
  page: p,
  browser,
}) => {
  await student(p, async () => {
    await assignment(p);
    const other = await browser.newContext({
      baseURL: webOrigin,
      storageState: { cookies: [], origins: [] },
    });
    try {
      const q = await other.newPage();
      await student(q, async () => {
        await q.goto(p.url());
        await expect(q.getByText(/Assignment unavailable/)).toBeVisible();
        expect(
          (await q.request.get("/api/v1" + new URL(p.url()).pathname)).status(),
        ).toBe(404);
      });
    } finally {
      await other.close();
    }
    await p.getByRole("button", { name: "Archive", exact: true }).click();
    await p.getByRole("button", { name: "Restore" }).click();
    await expect(
      p.getByRole("button", { name: "Archive", exact: true }),
    ).toBeVisible();
    await p.getByText("Delete permanently").click();
    await p.getByLabel("Type DELETE").fill("DELETE");
    await p.getByText("Delete unused record").click();
    await expect(p.getByText(/Assignment unavailable/)).toBeVisible();
  });
});
test("360px keyboard editing, overnight sleep and dated exception", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 360, height: 780 });
  await student(p, async () => {
    await p.goto("/availability");
    await p.getByLabel("Weekday").selectOption("6");
    await p.getByLabel("Weekly activity").selectOption("sleep");
    await p.getByLabel("Local start").fill("23:00");
    await p.getByLabel("Local end").fill("07:00");
    await p.getByLabel("Ends next day").press("Space");
    await p.getByLabel("Effective from").fill("2027-01-01");
    await p.getByRole("button", { name: "Add interval" }).press("Enter");
    await expect(p.getByText(/23:00 – 07:00 next day/)).toBeVisible();
    await p.reload();
    await p.getByText("Edit interval").press("Enter");
    await p.keyboard.press("Tab");
    await expect(p.getByLabel("Weekday").first()).toBeFocused();
    await p.getByLabel("Local end").first().fill("07:30");
    await p.getByText("Save interval").press("Enter");
    await expect(p.getByText(/23:00 – 07:30 next day/)).toBeVisible();
    await p.getByText("New dated commitment").press("Enter");
    await p.getByLabel("Protected time").selectOption("unavailable");
    await p.getByLabel("Start date and time").fill("2027-01-04T06:00");
    await p.getByLabel("End date and time").fill("2027-01-04T08:00");
    await p.getByText("Add commitment").press("Enter");
    await expect(p.getByText(/Dated unavailable overlaps/)).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(360);
  });
});
