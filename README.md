# SemesterFlow AI

SemesterFlow AI is an independent personal project building an intelligent academic execution and recovery agent for college and university students across institutions and majors. It aims to save planning time and show when coursework exceeds available hours. Its signature feature, Academic Recovery Mode, helps students adapt their plans when life interrupts them.

The United States is the intended first market for an eventual public release. International expansion is a later consideration. Development remains local, synthetic and mock-only for Gemini. Public release and live provider use require separate approval after eligibility, audience, privacy and security reviews.

**Status** — [Phase 0 planning](https://github.com/BirGeb23/SemesterFlow-AI/pull/1) is complete. The Phase 1 connection check passed [verification](PLANS.md#phase-1--foundation), including two runs of each Playwright scenario. [Phase 1](https://github.com/BirGeb23/SemesterFlow-AI/pull/3) is approved, merged and complete. [Phase 2](https://github.com/BirGeb23/SemesterFlow-AI/pull/5) is merged and complete. The [temporary risk acceptance](docs/phase-2-security.md) covers only isolated local testing with synthetic accounts and data. [Phase 3](https://github.com/BirGeb23/SemesterFlow-AI/pull/6) adds manual coursework, confirmed progress and protected time. Phase 3 is merged and complete. See [verification and limitations](docs/phase-3.md). [Phase 4 scheduling](docs/phase-4.md) was completed in [PR #7](https://github.com/BirGeb23/SemesterFlow-AI/pull/7). [Phase 5 workload analysis](docs/phase-5.md) is complete effective with the merge of [PR #8](https://github.com/BirGeb23/SemesterFlow-AI/pull/8). [Phase 6 Academic Recovery Mode](docs/phase-6.md) is complete effective on merge of [PR #9](https://github.com/BirGeb23/SemesterFlow-AI/pull/9). [Phase 7A offline syllabus review](docs/phase-7.md) is accepted and complete effective on the merge of [PR #10](https://github.com/BirGeb23/SemesterFlow-AI/pull/10). Phase 7B remains deferred and 7C pending. Use synthetic text only. PDF and external model calls are disabled.

**[Phase 8A offline review](docs/phase-8a.md)** — Sign into a synthetic account and open Workspace → Offline tools → Run read-only check. Five scripted reads report open coursework, deadlines, time, workload and risk. No live Gemini or academic changes. Phase 8A was accepted after all three personal checks passed and is complete on merge of [PR #13](https://github.com/BirGeb23/SemesterFlow-AI/pull/13). Final Phase 8 acceptance remains pending.

**[Phase 8B offline drafts](docs/phase-8b.md)** — Offline engineering accepted effective on [PR #14](https://github.com/BirGeb23/SemesterFlow-AI/pull/14) merge. Check the [Auth tooling conditions](docs/phase-8b-security.md) before use. The temporary decision ends at the next phase review or earlier triggers. On Schedule, choose a horizon, then Check draft scope. Review the remaining work, risk and exact request before creating a schedule or recovery draft. Find recent drafts restores unexpired previews after reload. Only your separate decision can activate a plan. Use a single local API process, the emulator and synthetic data. No live provider is connected.

See [offline evaluation and manual examples](docs/phase-7-offline.md) for evidence checks, benchmark limitations and the deferred PDF gate.

## Try the academic workspace

Open a saved course and expand **Review a syllabus**. Paste `Essay due 2027-03-08 16:00 UTC`, preview the disclosure and simulate extraction. Verify the line and select it explicitly to create an assignment. On a saved assignment use **Brief and effort suggestions** to review requirements or propose steps. These are scripted simulations. See the [walkthrough and limitations](docs/phase-7.md).

Start the full local stack below, register a synthetic account and follow **Open academic workspace** from Account. Use Courses to create a term, course and assignment. Record actual minutes, split the remaining work or confirm completion. Use Availability to protect weekly sleep and breaks and add dated exceptions. The [manual walkthrough](docs/local-development.md#try-phase-3) includes expected results.

## Check workload and deadlines

Workspace shows known effort, unresolved estimates and the most free time available across all courses. In Schedule select 1–14 dates and expand Deadline breakdown. A shared deficit is a lower bound under your declared availability. Work left out of a preview alone proves no shortage. See the [synthetic exercise](docs/local-development.md#try-phase-5).

## Review a study schedule

Follow the [two-window exercise](docs/local-development.md#two-unequal-windows) to verify the scheduler fits 100 minutes across unequal windows.

With the full local stack running, open [Schedule](http://localhost:3000/schedule) from Workspace. Set a horizon of 1–14 dates and generate a preview. Review the agenda, unplaced work, protected time and any missing estimates. Only Activate schedule replaces the current plan. Partial plans require acknowledgment. Scheduled time alone never changes actual progress. See the [synthetic walkthrough](docs/local-development.md#try-phase-4).

## Local accounts and storage

Follow the [Mac setup and verification guide](docs/local-development.md) to start PostgreSQL 17, migrate the isolated databases and run the Firebase Authentication Emulator. Use only synthetic accounts. See the [privacy rules](docs/privacy.md), [identity walkthrough](docs/architecture.md#how-a-local-account-works) and [verification record](docs/phase-2-verification.md) and [security review](docs/phase-2-security.md). The simpler setup below runs the public health check with authentication disabled.

[Project repository on GitHub](https://github.com/BirGeb23/SemesterFlow-AI)

## Run the foundation locally

Use Node 24 LTS (see `.nvmrc`), npm 11, Python 3.13 and uv. The tested versions are Node 24.24.0, npm 11.21.3, Python 3.13.5 and uv 0.11.8. No accounts, database or provider keys are required. The first install needs network access.

Run commands from the repository root in a POSIX shell. Select Node 24 with your version manager. If this checkout already has the project-local Node archive extracted under `.tools/node`, use `export PATH="$PWD/.tools/node/bin:$PATH"` in each frontend terminal instead. Keep the system Node installation unchanged.

**Terminal 1** — install the locked backend and start the API.

```sh
cd backend
uv sync --frozen
uv run --frozen uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

**Terminal 2** — verify the API, install the locked frontend and start Next.js.

```sh
curl -i http://127.0.0.1:8000/api/v1/health
node -v
cd frontend
npm ci --engine-strict
npm run dev:poll
```

Expect HTTP 200 and `{"status":"ok","service":"semesterflow-api"}`. Open [localhost:3000](http://localhost:3000). **Connected** confirms the browser received the expected API response. Stop FastAPI with Ctrl+C and select **Check again**. Restart FastAPI and select **Retry**. Use Ctrl+C in both terminals when done. For API exploration, open [FastAPI docs](http://127.0.0.1:8000/docs).

### Settings and troubleshooting

- Defaults work without environment files. For local overrides, copy each application's `.env.example` to a new `backend/.env` or `frontend/.env.local` in the corresponding directory. Leave existing local files intact. Keep real secrets out of templates, Git, logs and public variables.
- `NEXT_PUBLIC_API_BASE_URL` is bundled into the client. Use a public HTTP(S) address ending in `/api/v1`. Restart development or rebuild after changing it. The browser times out after five seconds.
- `APP_ENV` accepts development, test or production. `CORS_ALLOWED_ORIGINS` is a JSON array of explicit frontend origins. Production requires HTTPS origins. The local default permits `http://localhost:3000`. Opening the page at a different hostname can cause a browser error even if curl succeeds.
- Free ports 3000 and 8000 before starting. For file watcher errors, use `npm run dev:poll` (Webpack polling). On systems with native file events, `npm run dev` selects Turbopack. For a production build, run `npm run build` followed by `npm run start`.
- Node 25 falls outside the pinned toolchain. ESLint 9 is deprecated but required by the current React lint plugin. Revisit when the plugin supports ESLint 10. Avoid forced peer overrides.

### Quality checks

The full suite requires the [local services and migrations](docs/local-development.md). For a health-only run without them, select `uv run --frozen pytest tests/test_config.py tests/test_health.py` and `npm run test:e2e -- connectivity.spec.ts`. These subsets cannot establish academic or account acceptance.

From the repository root, with Node 24 selected and both dependency sets installed, run the following commands. Keep ports 3100 and 8100 free for Playwright. Development uses 3000 and 8000.

```sh
cd backend
uv lock --check
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy app tests
uv run --frozen pytest -q
cd ../frontend
npm run lint
npm run format:check
npm run typecheck
npm test
export PLAYWRIGHT_BROWSERS_PATH="$PWD/../.tools/browsers"
npx playwright install chromium --only-shell
npm run test:e2e
```

Playwright builds Next.js into `.next-e2e`, starts its own frontend (localhost:3100) and FastAPI (127.0.0.1:8100), and stops them after the run. It refuses to reuse existing listeners. The first browser scenario holds the initial request while checking loading and the disabled button, then sends it to the real API and verifies a keyboard recheck. The mobile scenario simulates a refused connection, removes the interception and retries against FastAPI. The HTTP-only test checks both servers and CORS.

For repeat verification from `frontend/`, run `npm run test:e2e -- connectivity.spec.ts --repeat-each=2 --reporter=list,html` with `PLAYWRIGHT_HTML_OPEN=never`. Expect six passes. View the local report with `npx playwright show-report`. If Chromium reports `MachPortRendezvousServer` permission denied before page creation, run the command in a permitted Mac Terminal session. No security settings need changing. A missing executable instead calls for the project-scoped browser install above. An HTTP-only pass does not verify the browser scenarios.

## Academic Recovery Mode

A student planned six hours of work, finished two, then lost the weekend to illness. Only three eligible hours remain before the deadline. **Academic Recovery Mode**, the signature feature, should preserve the two hours of progress, propose where to spend the remaining three available hours, and flag the one-hour shortfall. The student can compare changes, correct estimates, or ask for an extension. The deadline stays fixed until the student confirms a change. Sleep, essential commitments and required breaks stay protected.

Students can reject a proposal without disturbing their active schedule. Accepting a revised plan changes only SemesterFlow's internal schedule.

## Core MVP

| Capability | What the student can do |
| --- | --- |
| Academic records | Manage terms, courses, assignments, estimates, availability and progress manually. |
| Syllabus analysis | Review source excerpts, correct dates and confirm selected items before import. |
| Task decomposition | Turn an assignment into editable, ordered steps and check the total effort. |
| Constraint scheduling | Preview and activate study sessions that fit real availability. |
| Workload and risk | See competing deadlines, unallocated minutes and the reasons for warnings. |
| Academic Recovery Mode | Replan unfinished work after a disruption and compare the proposed changes. |
| Function-calling agent | Ask about workload and request proposals through authorized application functions. |

**Deferred** — Google Calendar and learning management system integrations, advanced personalization, OCR for scans, grade prediction, collaboration, institutional dashboards, native mobile apps and billing. Future calendar writes require separate, explicit student approval of the exact changes.

## How it will work

The Next.js interface calls FastAPI. Local identity uses the Firebase Authentication Emulator and PostgreSQL. Gemini will interpret documents and suggest steps or effort estimates. Validated, student-confirmed inputs will feed deterministic Python calculations for workload, feasibility, scheduling and recovery. Manual planning will remain available during model outages.

The first evaluation will compare ordinary planning and recovery time against manual workflows, check extraction and scheduling against labeled examples, and measure satisfaction and repeat use with consent. These are proposed measures with no results yet.

## Prototype milestones

| By the end of | Student experience |
| --- | --- |
| Phase 4 | Enter coursework and availability, activate a useful schedule and reopen it after reload. |
| Phase 6 | Record progress, miss a session and compare a revised plan with the original, without Gemini. |
| Phase 8 | Review syllabus imports, edit suggested steps and request recovery through the agent. |

Tests use isolated databases, synthetic identities and simulated provider responses alongside emulator checks. Early prototypes require no paid infrastructure. A planned session reserves time. Only recorded work counts as progress, and the student confirms completion. A schedule cannot guarantee an academic outcome.

## Project guide

- [Roadmap and phase gates](PLANS.md) — what to build, in what order, and how to verify it.
- [Architecture](docs/architecture.md) — component responsibilities, data model, APIs and trust boundaries.
- [Requirements](docs/requirements.md) — acceptance scenarios, security rules and evaluation methods.
- [Engineering instructions](AGENTS.md) — scope controls and working practices for contributors and coding agents.

## License

SemesterFlow AI is licensed under the [MIT License](LICENSE).
