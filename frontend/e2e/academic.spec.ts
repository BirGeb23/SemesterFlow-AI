import { randomUUID } from "node:crypto";
import { test, expect, type Page } from "@playwright/test";
import { webOrigin } from "./servers";
test.use({ trace: "off", video: "off", screenshot: "off" });

// Fourteen temporary identities per pass share the API's 30/minute auth budget.
// Space repeat groups out without changing the rate limiter or retrying tests.
test.beforeAll(async ({}, info) => {
  if (info.repeatEachIndex > 0) {
    info.setTimeout(90000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
  }
});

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

async function hours(p: Page, end = "13:00") {
  await p.goto("/availability");
  await p.getByLabel("Weekday").selectOption("0");
  await p.getByLabel("Local start").fill("09:00");
  await p.getByLabel("Local end").fill(end);
  await p.getByLabel("Effective from").fill("2027-01-01");
  await p.getByRole("button", { name: "Add interval" }).click();
  await expect(p.getByText("Monday · available")).toBeVisible();
}
async function preview(p: Page) {
  await p.goto("/schedule");
  await p.getByLabel("Planning horizon").selectOption("1");
  await p
    .getByRole("button", { name: "Generate preview", exact: true })
    .click();
  await expect(
    p.getByRole("heading", { name: "Preview", exact: true }),
  ).toBeVisible();
}
const currentPlan = (p: Page) =>
  p.getByRole("region", { name: "Current schedule" });
async function activate(p: Page) {
  await p.getByRole("button", { name: "Activate schedule" }).press("Enter");
  await expect(p.getByText("Schedule activated.")).toBeVisible();
  await expect(currentPlan(p)).toBeVisible();
}
test("schedule, activate, reload and advance time without progress", async ({
  page: p,
}) => {
  await student(p, async () => {
    await assignment(p);
    await hours(p);
    await p.setViewportSize({ width: 360, height: 780 });
    await preview(p);
    await expect(p.getByText("complete", { exact: true })).toBeVisible();
    await expect(p.getByText("180 min", { exact: true })).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(360);
    await activate(p);
    await p.setExtraHTTPHeaders({ "X-Test-Time": "later" });
    await p.reload();
    await expect(
      currentPlan(p)
        .getByText(/Elapsed/)
        .first(),
    ).toBeVisible();
    await currentPlan(p)
      .getByRole("link", { name: "Portfolio" })
      .first()
      .click();
    await expect(p.getByText("0 min worked", { exact: true })).toBeVisible();
    await expect(
      p.getByText(/^180 known min remaining · 0 unknown estimates$/),
    ).toBeVisible();
  });
});
test("reject a replacement and prevent stale activation", async ({
  page: p,
}) => {
  await student(p, async () => {
    await assignment(p);
    const url = p.url();
    await hours(p);
    await preview(p);
    await activate(p);
    await preview(p);
    await p.getByText("Reject preview").click();
    await expect(p.getByText(/Preview rejected/)).toBeVisible();
    await expect(currentPlan(p)).toBeVisible();
    await preview(p);
    const tab = await p.context().newPage();
    await tab.goto(url);
    await tab.getByLabel("New remaining minutes").fill("60");
    await tab.getByText("Revise remaining").click();
    await expect(tab.getByText(/^60 known min remaining/)).toBeVisible();
    await tab.close();
    await p.bringToFront();
    await p.evaluate(() => window.dispatchEvent(new Event("focus")));
    await expect(
      p
        .getByRole("region", { name: "Schedule preview" })
        .getByText(/Stale schedule/),
    ).toBeVisible();
    await expect(p.getByText("Activate schedule")).toBeDisabled();
  });
});
test("block empty capacity and require explicit partial approval", async ({
  page: p,
}) => {
  await student(p, async () => {
    await assignment(p);
    await preview(p);
    await expect(p.getByText("blocked", { exact: true })).toBeVisible();
    await expect(p.getByText("Activate schedule")).toBeDisabled();
    await hours(p, "10:00");
    await preview(p);
    await expect(
      p.getByText("120 min unplaced", { exact: true }),
    ).toBeVisible();
    await expect(p.getByText("Activate schedule")).toBeDisabled();
    await p.getByRole("checkbox").check();
    await activate(p);
    await expect(
      currentPlan(p).getByText("partial", { exact: true }),
    ).toBeVisible();
  });
});
test("preserve a locked session and isolate another student", async ({
  page: p,
  browser,
}) => {
  await student(p, async () => {
    await assignment(p);
    await hours(p);
    await preview(p);
    await activate(p);
    const first = currentPlan(p)
      .getByRole("button", { name: "Lock", exact: true })
      .first();
    await first.click();
    await expect(
      currentPlan(p).getByRole("button", { name: "Unlock" }),
    ).toBeVisible();
    const plan = await p.evaluate(async () =>
      (await fetch("/api/v1/schedules/current")).json(),
    );
    await preview(p);
    const previewBox = p.getByRole("region", { name: "Schedule preview" });
    await expect(previewBox.getByText(/Locked/)).toBeVisible();
    await activate(p);
    const after = await p.evaluate(async () =>
      (await fetch("/api/v1/schedules/current")).json(),
    );
    expect(after.sessions[0].starts_at).toBe(plan.sessions[0].starts_at);
    expect(after.sessions[0].locked).toBe(true);
    const other = await browser.newContext({ baseURL: webOrigin });
    try {
      const q = await other.newPage();
      await student(q, async () => {
        await q.goto("/schedule");
        await expect(q.getByText("No active schedule yet")).toBeVisible();
        expect(
          (await q.request.get("/api/v1/schedules/" + after.id)).status(),
        ).toBe(404);
      });
    } finally {
      await other.close();
    }
  });
});

async function riskSetup(p: Page, kind: string) {
  return p.evaluate(async (k) => {
    async function send(path: string, body: object, method = "POST") {
      const { csrf } = await (await fetch("/api/v1/auth/csrf")).json();
      const res = await fetch("/api/v1/" + path, {
        method,
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrf,
          "Idempotency-Key": crypto.randomUUID(),
        },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw Error(path + " " + res.status);
      return res.json();
    }
    await send("me/preferences", { daily_limit_minutes: 480 }, "PATCH");
    const term = await send("terms", {
      title: "Spring",
      starts_on: "2027-01-01",
      ends_on: "2027-05-01",
    });
    const c = await send("courses", { title: "Science", term_id: term.id });
    const day = "2027-01-11";
    const a = await send("assignments", {
      title: "Laboratory",
      course_id: c.id,
      initial_estimate_minutes:
        k === "missing" ? null : k === "shared" ? 240 : 90,
      deadline: { day, clock: k === "shared" ? "15:00" : "10:00", zone: "UTC" },
    });
    if (k === "shared")
      await send("assignments", {
        title: "Examination",
        course_id: c.id,
        initial_estimate_minutes: 240,
        deadline: { day, clock: "15:00", zone: "UTC" },
      });
    const { revision } = await (await fetch("/api/v1/availability")).json();
    await send(
      "availability",
      {
        revision,
        rules: [
          {
            kind: "available",
            weekday: 0,
            local_start: "09:00",
            local_end: "15:00",
            zone: "UTC",
            effective_from: day,
            ends_next_day: false,
          },
        ],
      },
      "PUT",
    );
    return a.id as string;
  }, kind);
}
const riskBox = (p: Page) => p.getByRole("region", { name: "Workload check" });
test.describe("workload evidence", () => {
  // Each pass needs 28 academic and 3 account attempts. Split both passes.
  test.beforeAll(async ({}, info) => {
    info.setTimeout(90000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
  });
  test("shared deficit across two assignments", async ({ page: p }) =>
    student(p, async () => {
      await riskSetup(p, "shared");
      await p.goto("/workspace");
      await expect(riskBox(p)).toContainText("At least 120 min short");
      await expect(riskBox(p)).toContainText("Critical");
    }));
  test("deadline shortage with later spare time", async ({ page: p }) =>
    student(p, async () => {
      await riskSetup(p, "early");
      await p.setViewportSize({ width: 360, height: 780 });
      await p.goto("/schedule");
      const box = riskBox(p);
      await box.getByText(/Deadline breakdown/).press("Enter");
      await expect(
        box.getByText(/30 min short by this deadline/),
      ).toBeVisible();
      await expect(box).not.toContainText("Across the entire range");
      expect(
        await p.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(360);
    }));
  test("missing effort requests review", async ({ page: p }) =>
    student(p, async () => {
      await riskSetup(p, "missing");
      await p.goto("/workspace");
      const box = riskBox(p);
      await box.getByText("Review coursework").click();
      await expect(box.getByText("Add an estimate")).toBeVisible();
      await expect(box).not.toContainText("Verified fit");
    }));
  test("fresh evidence after confirmed work", async ({ page: p }) =>
    student(p, async () => {
      const id = await riskSetup(p, "early");
      await p.goto("/schedule");
      await expect(riskBox(p)).toContainText("At least 30 min short");
      const tab = await p.context().newPage();
      await tab.goto("/assignments/" + id);
      await tab.getByLabel("Confirmed minutes worked").fill("40");
      await tab.getByText("Log work", { exact: true }).click();
      await expect(tab.getByText(/^50 known min remaining/)).toBeVisible();
      await tab.close();
      await p.bringToFront();
      await p.evaluate(() => window.dispatchEvent(new Event("focus")));
      await expect(riskBox(p)).toContainText("50 min due in this range");
      await expect(riskBox(p)).not.toContainText("min short");
    }));
});

test.describe("academic recovery", () => {
  test.beforeAll(async ({}, info) => {
    info.setTimeout(90000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
  });
  for (const kind of [
    "missed",
    "availability",
    "deadline",
    "prerequisites",
    "lock",
    "unknown",
    "stale",
    "mobile",
  ]) {
    test("recovery · " + kind, async ({ page: p }) =>
      student(p, async () => {
        if (kind === "mobile")
          await p.setViewportSize({ width: 360, height: 800 });
        const id = await riskSetup(p, "early");
        const base = await p.evaluate(
          async ({ id, k }) => {
            async function write(path: string, body: object, method = "POST") {
              const { csrf } = await (await fetch("/api/v1/auth/csrf")).json();
              const response = await fetch("/api/v1/" + path, {
                method,
                headers: {
                  "Content-Type": "application/json",
                  "Idempotency-Key": crypto.randomUUID(),
                  "X-CSRF-Token": csrf,
                },
                body: JSON.stringify(body),
              });
              if (!response.ok) throw Error(path + " " + response.status);
              return response.json();
            }
            const path = "assignments/" + id;
            const deadline = { day: "2027-01-11", clock: "15:00", zone: "UTC" };
            const a = await write(path, { revision: 1, deadline }, "PATCH");
            const draft = await write("schedules/generate", { days: 1 });
            await write("schedules/" + draft.id + "/activate", {
              digest: draft.digest,
            });
            if (k === "missed")
              await write(path + "/work-logs", {
                revision: a.revision,
                actual_minutes: 30,
              });
            if (k === "lock")
              await write(
                "study-sessions/" + draft.sessions[0].id,
                { revision: 1, locked: true },
                "PATCH",
              );
            if (["availability", "lock"].includes(k))
              await write("commitments", {
                kind: "unavailable",
                start: { ...deadline, clock: k === "lock" ? "09:00" : "10:00" },
                end: deadline,
              });
            if (k === "deadline")
              await write(
                path,
                {
                  revision: a.revision,
                  deadline: { ...deadline, clock: "10:00" },
                },
                "PATCH",
              );
            if (k === "unknown")
              await write("assignments", {
                title: "Unestimated",
                course_id: a.course_id,
                deadline,
              });
            if (k === "prerequisites") {
              const steps = await write(path + "/subtasks", {
                revision: a.revision,
                confirmed: true,
                revise_balance: true,
                steps: [
                  { title: "Read first", initial_estimate_minutes: 60 },
                  { title: "Then write", initial_estimate_minutes: 60 },
                ],
              });
              await write(
                "subtasks/" + steps[1].id + "/dependencies",
                { revision: 1, prerequisites: [steps[0].id] },
                "PUT",
              );
            }
            if (k === "mobile")
              await write(
                path,
                { revision: a.revision, remaining_estimate_minutes: 120 },
                "PATCH",
              );
            return draft.id;
          },
          { id, k: kind },
        );
        if (kind === "missed")
          await p.setExtraHTTPHeaders({ "X-Test-Time": "later" });
        await p.goto("/schedule");
        const r = p.getByRole("region", { name: "Academic recovery" });
        await r.getByText("Review recovery", { exact: true }).press("Enter");
        const preview = r.getByRole("button", {
          name: "Compare recovery options",
        });
        await preview.press("Enter");
        if (kind === "lock") {
          await expect(r.getByRole("alert")).toContainText(/lock|reservation/i);
          await expect(r.getByRole("button", { name: /Approve/ })).toHaveCount(
            0,
          );
          return;
        }
        await expect(r.getByText(/Comparison ready/)).toBeVisible();
        if (kind === "missed") {
          await expect(r).toContainText("30 min logged");
          await r.getByRole("button", { name: /Reject options/ }).click();
          await expect(r).toContainText("Recovery rejected");
          expect(
            (await (await p.request.get("/api/v1/schedules/current")).json())
              .id,
          ).toBe(base);
          await preview.click();
        }
        const option = r.getByRole("article").first();
        const approve = option.getByRole("button", { name: /Approve/ });
        if (kind === "stale") {
          const q = await p.context().newPage();
          await q.goto("/assignments/" + id);
          await q.getByLabel("Confirmed minutes worked").fill("10");
          await q.getByText("Log work", { exact: true }).click();
          await expect(q.getByText(/^80 known min remaining/)).toBeVisible();
          await q.close();
          await p.bringToFront();
          if (await approve.isEnabled()) await approve.click();
          await expect(r.getByRole("alert")).toContainText(/stale|changed/i);
          expect(
            (await (await p.request.get("/api/v1/schedules/current")).json())
              .id,
          ).toBe(base);
          return;
        }
        if (["availability", "deadline", "unknown"].includes(kind)) {
          await expect(approve).toBeDisabled();
          await expect(option).toContainText(
            kind === "unknown" ? "Unestimated" : "30 min unplaced",
          );
          await option.getByRole("checkbox").check();
        }
        if (kind === "prerequisites") {
          await option.getByText("Proposed sessions").click();
          await expect(option).toContainText(/Read first.*Then write/s);
        }
        if (kind === "mobile")
          expect(
            await p.evaluate(() => document.documentElement.scrollWidth),
          ).toBeLessThanOrEqual(360);
        await approve.press("Enter");
        await expect(r).toContainText("Recovery active");
        await p.reload();
        await expect(r).toContainText("Recovery active");
        const current = await (
          await p.request.get("/api/v1/schedules/current")
        ).json();
        expect(current.id).not.toBe(base);
        if (kind === "missed")
          expect(current.result.balances[0].pending).toBe(60);
      }),
    );
  }
});

test.describe("Offline academic review", () => {
  test.beforeAll(async ({}, info) => {
    info.setTimeout(90000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
  });
  const source = "Essay due 2027-04-03 14:00 UTC";
  async function open(p: Page, brief = false) {
    await assignment(p);
    if (!brief) await p.getByRole("link", { name: /← Design/ }).click();
    const summary = p.locator(".intake > summary").filter({
      hasText: brief ? "Brief and effort suggestions" : "Review a syllabus",
    });
    await expect(summary).toBeVisible();
    await summary.press("Enter");
    await expect(p.locator(".intake textarea")).toBeVisible();
  }
  async function review(p: Page, value: string) {
    await p.locator(".intake textarea").fill(value);
    await p.getByText("Preview disclosure", { exact: true }).click();
    await p.getByText("Consent and simulate").click();
    await expect(p.getByText("Evidence review")).toBeVisible();
  }
  test("paste with keyboard at 360px and approve one record", async ({
    page: p,
  }) =>
    student(p, async () => {
      await p.setViewportSize({ width: 360, height: 780 });
      await open(p);
      await review(p, source);
      const row = p.getByLabel("Select Essay");
      await expect(row).not.toBeChecked();
      await expect(p.locator("blockquote")).toHaveText(source);
      expect(
        await p.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(360);
      await row.check();
      await p.getByText("Confirm selected assignments").click();
      await expect(p.getByRole("link", { name: "Essay" })).toBeVisible();
    }));
  test("brief shows duration as reference and PDF stays disabled", async ({
    page: p,
  }) =>
    student(p, async () => {
      await open(p, true);
      await review(p, "Duration: 120 minutes");
      await expect(p.getByText(/PDF disabled/)).toBeVisible();
      await expect(
        p.getByRole("article").getByText("Reference only", { exact: true }),
      ).toBeVisible();
      await expect(p.getByText("Confirm selected assignments")).toHaveCount(0);
    }));
  test("reject oversized and encoded proxy uploads", async ({ page: p }) => {
    const url = "/api/v1/syllabus-imports/" + randomUUID() + "/content";
    for (const [value, type, code] of [
      ["x".repeat(65537), "text/plain", 413],
      ["pdf", "application/pdf", 415],
      ["encoded", "text/plain", 413],
    ] as const) {
      const res = await p.request.put(url, {
        data: value,
        headers: {
          "Content-Type": type,
          ...(value === "encoded" ? { "Content-Encoding": "gzip" } : {}),
        },
      });
      expect(res.status()).toBe(code);
    }
  });
  test("ambiguous dates require correction", async ({ page: p }) =>
    student(p, async () => {
      await open(p);
      await review(p, "Essay due April 3");
      await expect(p.getByText("Confirm date, time and zone")).toBeVisible();
      await p.getByText("Correct line 1").click();
      await p.getByLabel("Calendar day").fill("2027-04-03");
      await p.getByLabel("Local clock").fill("14:00");
      await p.getByLabel("IANA zone").fill("UTC");
      await p
        .getByRole("button", { name: "Save correction", exact: true })
        .click();
      await expect(p.getByText(/Student correction/)).toBeVisible();
      await expect(p.getByLabel("Select Essay")).not.toBeChecked();
    }));
  test("conflicting revision retains existing deadline", async ({ page: p }) =>
    student(p, async () => {
      await open(p);
      await review(p, source.replace("Essay", "Portfolio"));
      await expect(p.getByText("Conflicting revision")).toBeVisible();
      await expect(p.getByText(/Existing record · 2027-05-01/)).toBeVisible();
      await expect(p.getByText("Confirm selected assignments")).toBeDisabled();
    }));
  test("decomposition requires revised balance", async ({ page: p }) =>
    student(p, async () => {
      await open(p, true);
      await p.getByText("Simulate steps").click();
      const confirm = p.getByText("Confirm remaining work");
      await expect(confirm).toBeDisabled();
      await p.getByLabel("Accept revised remaining balance").check();
      await confirm.click();
      await expect(
        p.getByText(/^90 known min remaining · 0 unknown estimates$/).first(),
      ).toBeVisible();
    }));
  test("stale selection cannot commit", async ({ page: p }) =>
    student(p, async () => {
      await open(p);
      await review(p, source);
      await p.getByLabel("Select Essay").check();
      await p.getByLabel("Assignment name").fill("Other work");
      await p.getByRole("button", { name: "Add assignment" }).click();
      await expect(p.getByRole("link", { name: "Other work" })).toBeVisible();
      await p.getByText("Confirm selected assignments").click();
      await expect(p.locator(".intake [role=alert]")).toContainText("stale");
    }));
  test("manual entry survives unavailable analysis", async ({ page: p }) =>
    student(p, async () => {
      await open(p);
      await p.route("**/analyze", (r) => r.fulfill({ status: 503, json: {} }));
      await p.locator(".intake textarea").fill(source);
      await p.getByText("Preview disclosure", { exact: true }).click();
      await p.getByText("Consent and simulate").click();
      await expect(p.locator(".intake [role=alert]")).toBeVisible();
      await p.getByLabel("Assignment name").fill("Manual essay");
      await p.getByRole("button", { name: "Add assignment" }).click();
      await expect(p.getByRole("link", { name: "Manual essay" })).toBeVisible();
    }));
  test("equivalent afternoon deadline stays unselected and discard is read-only", async ({
    page: p,
  }) =>
    student(p, async () => {
      await open(p);
      await review(p, "Workshop due 2028-04-08 4:00 PM UTC");
      const article = p.locator(".intake article");
      await expect(article).toContainText("16:00:00 UTC");
      await expect(article.getByRole("checkbox")).not.toBeChecked();
      await p
        .getByRole("button", { name: "Discard review", exact: true })
        .click();
      await expect(p.getByLabel("Paste syllabus")).toBeVisible();
      await p.reload();
      await expect(p.getByRole("link", { name: "Portfolio" })).toBeVisible();
      await expect(p.getByRole("link", { name: "Workshop" })).toHaveCount(0);
    }));
});

test.describe("Offline read-only tools", () => {
  test.beforeAll(async ({}, info) => {
    info.setTimeout(90000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
  });
  test("academic records, upcoming deadline and workload", async ({
    page: p,
  }) =>
    student(p, async () => {
      await riskSetup(p, "early");
      await p.goto("/workspace");
      const box = p.getByRole("region", { name: "Offline tools" });
      await box.getByRole("button").press("Enter");
      await expect(box).toContainText("2 academic records");
      await expect(box).toContainText("Laboratory · upcoming");
      await expect(box).toContainText("90 known minutes");
      await expect(box).toContainText("At least 30 min short");
      await expect(box).toContainText("Optimistic upper bound 360 min");
    }));
  test("unknown estimates remain uncertain", async ({ page: p }) =>
    student(p, async () => {
      await riskSetup(p, "missing");
      await p.goto("/workspace");
      const box = p.getByRole("region", { name: "Offline tools" });
      await box.getByRole("button").click();
      await expect(box).toContainText("1 unknown estimates");
      await expect(box).toContainText("missing information");
      await expect(box).not.toContainText("verified fit");
    }));
  test("missed session preserves work and invalidates fit", async ({
    page: p,
  }) =>
    student(p, async () => {
      await riskSetup(p, "early");
      await p.evaluate(async () => {
        async function post(path: string, body: object) {
          const { csrf } = await (await fetch("/api/v1/auth/csrf")).json();
          const res = await fetch("/api/v1/" + path, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": csrf,
              "Idempotency-Key": crypto.randomUUID(),
            },
            body: JSON.stringify(body),
          });
          if (!res.ok) throw Error(path);
          return res.json();
        }
        const plan = await post("schedules/generate", { days: 7 });
        if (!plan.sessions.length) throw Error("No session");
        await post("schedules/" + plan.id + "/activate", {
          acknowledge_partial: true,
          digest: plan.digest,
        });
      });
      await p.setExtraHTTPHeaders({ "x-test-time": "later" });
      await p.goto("/workspace");
      const box = p.getByRole("region", { name: "Offline tools" });
      await box.getByRole("button").click();
      await expect(box).toContainText("Laboratory · overdue");
      await expect(box).toContainText("90 known minutes");
      await expect(box).toContainText("Plan: stale");
      await expect(box).toContainText("Risk level: critical");
    }));
  async function invoke(p: Page, body: object) {
    return p.evaluate(async (body) => {
      const { csrf } = await (await fetch("/api/v1/auth/csrf")).json();
      const res = await fetch("/api/v1/agent/mock", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify(body),
      });
      return res.status;
    }, body);
  }
  const call = { id: "one", name: "get_academic_records", args: {} };
  test("unsupported tools, identity overrides and stale revisions", async ({
    page: p,
  }) =>
    student(p, async () => {
      await riskSetup(p, "early");
      expect(
        await invoke(p, { calls: [{ ...call, name: "generate_schedule" }] }),
      ).toBe(422);
      expect(
        await invoke(p, {
          calls: [{ ...call, args: { owner_id: randomUUID() } }],
        }),
      ).toBe(422);
      expect(await invoke(p, { calls: [call], revision: 0 })).toBe(409);
    }));
  test("repeated and cancelled calls preserve workspace", async ({ page: p }) =>
    student(p, async () => {
      await riskSetup(p, "shared");
      const snapshot = () =>
        p.evaluate(async () => (await fetch("/api/v1/workspace")).json());
      const before = await snapshot();
      for (const status of [200, 200])
        expect(await invoke(p, { calls: [call] })).toBe(status);
      expect(await invoke(p, { calls: [call, call] })).toBe(422);
      expect(await invoke(p, { calls: [call], cancelled: true })).toBe(409);
      expect(await snapshot()).toEqual(before);
    }));
  test("foreign record denied", async ({ page: p, browser }) =>
    student(p, async () => {
      const id = await riskSetup(p, "early");
      const second = await browser.newPage();
      try {
        await student(second, async () => {
          expect(
            await invoke(second, {
              calls: [{ ...call, args: { assignment_id: id } }],
            }),
          ).toBe(404);
        });
      } finally {
        await second.close();
      }
    }));
});

test.describe("Student-requested offline drafts", () => {
  // Keep both passes within the shared synthetic identity budget.
  test.beforeAll(async ({}, info) => {
    info.setTimeout(90000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
  });
  const panel = (p: Page) =>
    p.getByRole("region", { name: "Offline draft tools" });
  const previewBox = (p: Page) =>
    p.getByRole("region", { name: "Schedule preview" });
  const recoveryBox = (p: Page) =>
    p.getByRole("region", { name: "Academic recovery" });
  async function send(
    p: Page,
    path: string,
    body: object,
    key = randomUUID() as string,
    method = "POST",
  ) {
    return p.evaluate(
      async ({ path, body, key, method }) => {
        const { csrf } = await (await fetch("/api/v1/auth/csrf")).json();
        const res = await fetch("/api/v1/" + path, {
          method,
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": csrf,
            "Idempotency-Key": key,
          },
          body: JSON.stringify(body),
        });
        return { status: res.status, data: await res.json() };
      },
      { path, body, key, method },
    );
  }
  async function get(p: Page, path: string) {
    const res = await p.request.get("/api/v1/" + path);
    expect(res.ok()).toBeTruthy();
    return res.json();
  }
  async function ready(p: Page) {
    const id = await riskSetup(p, "early");
    await p.goto("/schedule");
    await p.getByLabel("Planning horizon").selectOption("1");
    await expect(panel(p)).toBeVisible();
    return id;
  }
  async function active(p: Page, minutes = 90) {
    const id = await riskSetup(p, "early");
    const task = await send(
      p,
      "assignments/" + id,
      {
        revision: 1,
        remaining_estimate_minutes: minutes,
        deadline: { day: "2027-01-11", clock: "15:00", zone: "UTC" },
      },
      randomUUID(),
      "PATCH",
    );
    expect(task.status).toBe(200);
    const draft = (await send(p, "schedules/generate", { days: 1 })).data;
    expect(
      (
        await send(p, "schedules/" + draft.id + "/activate", {
          digest: draft.digest,
        })
      ).status,
    ).toBe(200);
    return { draft, course: task.data.course_id };
  }
  async function requestDraft(p: Page, kind = "schedule") {
    const box = panel(p);
    await box.getByText("Check draft scope").click();
    await box
      .getByText(
        kind === "schedule"
          ? "Create schedule draft"
          : "Create recovery drafts",
      )
      .click();
    await expect(box).toContainText("Review the draft below");
  }
  async function prepared(p: Page) {
    const key = randomUUID();
    const body = {
      revision: (await get(p, "availability")).revision,
      base_id: null,
      call: { name: "generate_schedule", args: { days: 1 }, id: "one" },
    };
    const result = await send(p, "agent/proposal-scope", body, key);
    expect(result.status).toBe(200);
    return { key, data: result.data };
  }
  test("schedule draft preserves academic state", async ({ page: p }) =>
    student(p, async () => {
      await ready(p);
      const before = await get(p, "workspace");
      await requestDraft(p);
      await expect(previewBox(p)).toBeVisible();
      expect(await get(p, "schedules/current")).toBeNull();
      expect(await get(p, "workspace")).toEqual(before);
    }));
  test("January 11 missed session retains 90 minutes", async ({ page: p }) =>
    student(p, async () => {
      await active(p);
      await p.setExtraHTTPHeaders({ "x-test-time": "missed" });
      await p.goto("/schedule");
      await p.getByLabel("Planning horizon").selectOption("1");
      await panel(p).getByText("Check draft scope").click();
      await expect(panel(p)).toContainText("90 known minutes remaining");
      await expect(panel(p)).toContainText("Plan evidence: stale");
      await panel(p).getByText("Create recovery drafts").click();
      await expect(recoveryBox(p)).toContainText("0 min logged");
      await expect(recoveryBox(p).getByRole("article").first()).toBeVisible();
    }));
  test("student applies one alternative and closes its sibling", async ({
    page: p,
  }) =>
    student(p, async () => {
      const { course } = await active(p, 60);
      expect(
        (
          await send(p, "assignments", {
            title: "Earlier",
            course_id: course,
            initial_estimate_minutes: 60,
            deadline: { day: "2027-01-11", clock: "10:00", zone: "UTC" },
          })
        ).status,
      ).toBe(201);
      await p.goto("/schedule");
      await p.getByLabel("Planning horizon").selectOption("1");
      await p.getByLabel("Draft type and reason").selectOption("deadline");
      await requestDraft(p, "recovery");
      const articles = recoveryBox(p).getByRole("article");
      await expect(articles).toHaveCount(2);
      const event = await get(
        p,
        "recovery/" + (await get(p, "agent/recent-drafts")).drafts[0].id,
      );
      await articles
        .first()
        .getByRole("button", { name: /Approve/ })
        .click();
      await expect
        .poll(async () => (await get(p, "schedules/current")).id)
        .toBe(event.options[0].id);
      expect((await get(p, "schedules/" + event.options[1].id)).state).toBe(
        "rejected",
      );
    }));
  test("recover after reload and reject without replacement", async ({
    page: p,
  }) =>
    student(p, async () => {
      const { draft } = await active(p);
      await p.goto("/schedule");
      await requestDraft(p, "recovery");
      await p.reload();
      await panel(p).getByText("Find recent drafts").click();
      await panel(p)
        .getByRole("button", { name: /Review recovery/ })
        .click();
      await recoveryBox(p)
        .getByText(/Reject options/)
        .click();
      await expect(recoveryBox(p)).toContainText("Recovery rejected");
      expect((await get(p, "schedules/current")).id).toBe(draft.id);
    }));
  test("missing intent and model approval denied", async ({ page: p }) =>
    student(p, async () => {
      await ready(p);
      const { key, data } = await prepared(p);
      for (const [body, status] of [
        [{ ...data, ticket: randomUUID() }, 409],
        [{ ...data, approve: true }, 422],
        [{ ...data, call: { ...data.call, name: "activate" } }, 422],
      ] as const)
        expect(
          (await send(p, "agent/proposal-intents", body, key)).status,
        ).toBe(status);
      expect((await get(p, "agent/recent-drafts")).drafts).toHaveLength(0);
    }));
  test("foreign operation and unauthenticated status denied", async ({
    page: p,
    browser,
  }) =>
    student(p, async () => {
      await ready(p);
      const { key, data } = await prepared(p);
      const q = await browser.newPage();
      const lookup = { operation: key, name: data.call.name };
      try {
        await q.goto(webOrigin + "/login");
        expect((await send(q, "agent/proposal-status", lookup)).status).toBe(
          401,
        );
        await student(q, async () => {
          expect(
            (await send(q, "agent/proposal-intents", data, key)).status,
          ).toBe(409);
          expect(
            (await send(p, "agent/proposal-intents", data, key)).status,
          ).toBe(200);
          expect(
            (await send(q, "agent/proposal-status", lookup)).data.outcome,
          ).toBe("unknown");
        });
      } finally {
        await q.close();
      }
    }));
  test("concurrent operations and replay leave one draft", async ({
    page: p,
  }) =>
    student(p, async () => {
      await ready(p);
      const { key, data } = await prepared(p);
      const calls = await Promise.all(
        [1, 2].map(() => send(p, "agent/proposal-intents", data, key)),
      );
      expect(calls.some((x) => x.status === 200)).toBeTruthy();
      expect(
        calls.every((x) => [200, 409, 429].includes(x.status)),
      ).toBeTruthy();
      expect((await send(p, "agent/proposal-intents", data, key)).status).toBe(
        200,
      );
      expect((await get(p, "agent/recent-drafts")).drafts).toHaveLength(1);
    }));
  test("revision and active base invalidate scope", async ({ page: p }) =>
    student(p, async () => {
      const id = await ready(p);
      const first = await prepared(p);
      expect(
        (
          await send(
            p,
            "assignments/" + id,
            { revision: 1, priority: "high" },
            randomUUID(),
            "PATCH",
          )
        ).status,
      ).toBe(200);
      expect(
        (await send(p, "agent/proposal-intents", first.data, first.key)).status,
      ).toBe(409);
      const second = await prepared(p);
      const d = (await send(p, "schedules/generate", { days: 1 })).data;
      expect(
        (
          await send(p, "schedules/" + d.id + "/activate", {
            digest: d.digest,
            acknowledge_partial: true,
          })
        ).status,
      ).toBe(200);
      expect(
        (await send(p, "agent/proposal-intents", second.data, second.key))
          .status,
      ).toBe(409);
    }));
  test("expired proposal cannot activate", async ({ page: p }) =>
    student(p, async () => {
      await ready(p);
      const { key, data } = await prepared(p);
      const r = (await send(p, "agent/proposal-intents", data, key)).data
        .receipt;
      await p.setExtraHTTPHeaders({ "x-test-time": "later" });
      expect(
        (
          await send(p, "agent/proposal-status", {
            operation: key,
            name: data.call.name,
          })
        ).data.receipt.state,
      ).toBe("expired");
      expect(
        (
          await send(p, "schedules/" + r.id + "/activate", {
            digest: r.digest,
            acknowledge_partial: true,
          })
        ).status,
      ).toBe(409);
    }));
  test("cancel before submission leaves no draft", async ({ page: p }) =>
    student(p, async () => {
      await ready(p);
      await panel(p).getByText("Check draft scope").click();
      await panel(p).getByText("Cancel request").click();
      expect((await get(p, "agent/recent-drafts")).drafts).toHaveLength(0);
    }));
  test("lost response reconciled without retry", async ({ page: p }) =>
    student(p, async () => {
      await ready(p);
      let attempts = 0;
      await p.route("**/agent/proposal-intents", async (route) => {
        attempts++;
        const response = await route.fetch();
        expect(response.status()).toBe(200);
        await route.abort();
      });
      await requestDraft(p);
      expect(attempts).toBe(1);
      expect((await get(p, "agent/recent-drafts")).drafts).toHaveLength(1);
    }));
  test("locked session survives narrow keyboard review of partial draft", async ({
    page: p,
  }) =>
    student(p, async () => {
      const { draft, course } = await active(p);
      expect(
        (
          await send(
            p,
            "study-sessions/" + draft.sessions[0].id,
            { revision: 1, locked: true },
            randomUUID(),
            "PATCH",
          )
        ).status,
      ).toBe(200);
      expect(
        (
          await send(p, "assignments", {
            title: "Unknown task",
            course_id: course,
            deadline: { day: "2027-01-11", clock: "10:00", zone: "UTC" },
          })
        ).status,
      ).toBe(201);
      await p.setViewportSize({ width: 360, height: 780 });
      await p.goto("/schedule");
      await p.getByLabel("Draft type and reason").selectOption("schedule");
      await panel(p).getByText("Check draft scope").press("Enter");
      await expect(panel(p)).toContainText("1 unknown estimates");
      await panel(p).getByText("Create schedule draft").press("Enter");
      await expect(previewBox(p).getByText("Activate schedule")).toBeDisabled();
      await previewBox(p).getByRole("checkbox").check();
      await expect(previewBox(p).getByText("Activate schedule")).toBeEnabled();
      const saved = await get(
        p,
        "schedules/" + (await get(p, "agent/recent-drafts")).drafts[0].id,
      );
      expect(
        saved.sessions.some(
          (s: { locked: boolean; starts_at: string }) =>
            s.locked && s.starts_at === draft.sessions[0].starts_at,
        ),
      ).toBeTruthy();
    }));
});
