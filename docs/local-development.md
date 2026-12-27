# SemesterFlow through Phase 7A on a Mac

Use only disposable, invented accounts on a trusted, single-user computer. Read the [retention and deletion policy](privacy.md) first. No production Firebase project, key, login, Docker or paid service is required. Do not open the emulator to the network.

## Prepare

Start each terminal in the repository root. In this checkout the native Node and PostgreSQL binaries are already under the ignored .tools directory. Use this prelude in **each** terminal, adjusting the directory on another machine.

```sh
cd /Users/birukgebru/Documents/Codex/SemesterFlow-AI
export PATH="$PWD/.tools/node/bin:$PWD/.tools/pg/bin:$PATH"
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.tools/browsers"
export UV_CACHE_DIR="$PWD/.tools/uv-cache" npm_config_cache="$PWD/.tools/npm-cache"
node -v
npm -v
uv --version
postgres -V
```

On a fresh checkout first select Node 24 LTS with npm 11, Python 3.13, uv and native PostgreSQL 17.x. A Homebrew user missing PostgreSQL can run `brew install postgresql@17` and then `export PATH="$(brew --prefix postgresql@17)/bin:$PATH"` in each terminal. Leave any existing system service alone. Keep the checkout path short enough for a Unix socket (under 100 bytes including `/.tools/pgdata/.s.PGSQL.55432`).

Install once from the three lockfiles. Network access is required for fresh installs.

```sh
(cd backend && uv sync --frozen --python 3.13)
(cd tools/firebase && npm ci)
(cd frontend && npm ci && npx --no-install playwright install chromium --only-shell)
```

## Start services

**Terminal A** initializes an isolated PostgreSQL 17 cluster if absent and runs it in the foreground. Wait for it to accept connections. Keep it running.

```sh
sh tools/postgres.sh start
```

**Terminal B** runs only Firebase Auth on 127.0.0.1 port 9099. Do not run firebase login or export emulator data. Leave this running.

```sh
export XDG_CONFIG_HOME="$PWD/.tools/config" FIREBASE_CLI_DISABLE_UPDATE_CHECK=true
cd tools/firebase
./node_modules/.bin/firebase emulators:start --only auth --project demo-semesterflow
```

**Terminal C** creates missing databases on the private socket and migrates them. Stop on any error. Use the checkout owner's OS account. Peer authentication uses the current OS user. PostgreSQL listens on a socket under .tools/pgdata with port number 55432 and has no TCP listener.

```sh
sh tools/postgres.sh create
cd backend
APP_ENV=development DB_TARGET=dev uv run --frozen alembic upgrade head
APP_ENV=development DB_TARGET=dev uv run --frozen alembic current
APP_ENV=test DB_TARGET=test uv run --frozen alembic upgrade head
APP_ENV=test DB_TARGET=e2e uv run --frozen alembic upgrade head
APP_ENV=development DB_TARGET=dev AUTH_MODE=emulator FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 uv run --frozen uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Expect revision 0008. The database names are semesterflow_dev, semesterflow_test and semesterflow_e2e respectively. Never downgrade the development database to test a migration. The migration test upgrades, downgrades and reapplies the revision on an empty temporary schema in semesterflow_test and rolls back. Inspect offline DDL with `uv run --frozen alembic upgrade head --sql` in backend. This does not execute it.

**Terminal D** starts Next.js.

```sh
curl -i http://127.0.0.1:8000/api/v1/health
cd frontend
npm run dev
```

Open [localhost](http://localhost:3000/) and check for Connected. Visit Create account with a unique invented address ending in @example.test and a disposable 12–128 character password. Decline password saving. For a non-UTC persistence example, change the time zone to Africa/Addis_Ababa, save it, change the required break to 15 and save preferences. Reload, sign out, sign in, and check both values. Under Delete account re-enter the same credentials and type DELETE. Verify the profile is inaccessible. Delete synthetic accounts before stopping Firebase. Stop the web and API processes you started with Control-C before rebuilding. Leave unrelated listeners alone. Keep A and B running for tests.

## Try Phase 3

1. With the emulator enabled in Terminal C, confirm that GET /api/v1/auth/csrf responds with 200 and a cookie-free GET /api/v1/me responds with 401. A green public status alone cannot establish this. From Account open the workspace. Use only invented records.
2. Add Spring (January to June 2027), Design and Portfolio. Set 180 minutes and a date without a clock. In the workspace confirm the time prompt. Edit the assignment, replace the deadline with an explicit date, time and IANA zone, then reload. Changing the account zone changes only its display.
3. Log 30 minutes. Expect 150 left. Correct that entry to 20 and expect 160. Revise the remaining budget to 120. Split into Read and Write with 60 each. Confirm the balance, set Read as a prerequisite for Write and verify a reverse edge fails. Complete both and then confirm the assignment separately.
4. Enter Sunday sleep from 23:00 to 07:00 with Ends next day selected and an effective start of January 1, 2027 in UTC. Add an unavailable interval January 4, 2027 from 06:00 to 08:00 UTC. Reload and look for the overlap. Verify focus and activation with Tab, Space and Enter.
5. Archive and restore the assignment. Its history blocks permanent removal. Create a separate unused assignment and type DELETE to remove it. In a second private browser context create another synthetic account and check that the first account's course and assignment links reveal no data.
6. Delete both synthetic accounts through Account, including reauthentication. Keep the emulator running through cleanup.

## Try Phase 4

Use a separate fresh synthetic student for each exercise. For both exercises set Account → Time zone to UTC and save. Set Daily study limit to 240, Shortest session to 25, Preferred session to 50, Longest session to 90 and Required break to 10 minutes. Click Save preferences. Use normal priority, a term covering tomorrow in UTC and a two-day horizon including today. Set all weekly rules to UTC, effective tomorrow on tomorrow's weekday. Do not add other work or rules.

### Two unequal windows

1. Open Workspace → Courses. Add a term and a course called Design. Open Design. Add two independent assignments called Task A and Task B, with initial estimates of 60 and 40 minutes respectively. Give both the same confirmed deadline tomorrow at 11:10 UTC.
2. Open Availability → New weekly interval. Choose available, 09:00–09:40 and click Add interval. Repeat with 09:50–10:50. Leave the ten-minute gap free of commitments.
3. Open Schedule → Planning horizon → 2 days → Generate preview. Expect Task B at 09:00–09:40 followed by Task A at 09:50–10:50. Verify 100 minutes scheduled, zero known unplaced, zero unknown estimates and complete status.
4. Activate, reload and confirm the same times. Verify the assignments still require 60 and 40 minutes. Delete only the disposable test student when finished.

### Consolidating two fragments

Use the preferences above on a fresh synthetic account. In Courses add independent tasks A (50 minutes) and B (25 minutes) due tomorrow at 11:10 UTC. In Availability add two available windows tomorrow from 09:00 to 09:25 and 09:35 to 10:25 UTC. Generate a two-day preview. Expect B first, ten minutes of rest and A second, 75 scheduled and zero outstanding. Activate and reload to verify persistence. This exercise is optional following the successful owner review.

### Full and partial review

1. Use the full authenticated setup above and a synthetic student. Choose UTC in Account. For an easy example, use tomorrow's UTC date and weekday, even if your local weekday is different.
2. In Courses create a term covering tomorrow, a course called Design, and Portfolio with 120 minutes due tomorrow at 11:10 UTC. Use the preferences above.
3. In Availability add two weekly available intervals on tomorrow's weekday, 09:00–10:00 and 10:10–11:10 UTC, effective tomorrow. Keep the intervening ten minutes free for rest.
4. In Schedule choose two days including today and generate. Expect two 60-minute sessions, 120 scheduled, zero unplaced. Activate and reload. The assignment still has 120 minutes of remaining work.
5. Lock the first block, regenerate and verify its time. Reject the preview and check the current schedule remains. Unlock it. Revise remaining effort to 180 and regenerate. Expect 120 placed and 60 unplaced. Review the gap before explicitly acknowledging a partial plan.
6. With a preview open, change availability or the estimate in another tab. Return and verify that stale activation is refused. Mark Portfolio complete and regenerate to see no work due. An empty result cannot replace the active plan. Delete the synthetic account via Account after testing.

## Try Phase 5

Use fresh synthetic accounts and UTC dates. Set Account to UTC, daily limit 480, shortest 25, preferred 50, longest 90 and break 10 minutes. Save. In Courses add a term covering tomorrow, then a course called Science. Use a two-day horizon including today on Schedule. All weekly windows below are effective tomorrow UTC on its weekday.

1. Add Lab and Project, 240 minutes each, normal priority, both due tomorrow at 15:00 UTC. Add available time 09:00–15:00. Workspace should show Critical and at least 120 minutes short. Expand Deadline breakdown in Schedule. The shortfall is shared.
2. With another account and the same preferences and availability, enter only Reading, 90 minutes due tomorrow at 10:00. Expect 30 minutes short by that deadline and no whole-period shortage. Open Reading in another tab and log 40 confirmed minutes. Return to Schedule. Expect 50 minutes due and no proven shortage. A fit still needs a validated plan.
3. Leave an estimate blank on another assignment and omit its due time. Check Review coursework for corrections. An unknown estimate cannot erase an already proven gap. Remove the uncertainty by filling the missing information before testing a fit.
4. To see Low, use a fresh account with only a 60-minute assignment due tomorrow at 15:00 and the same availability. Generate and activate a complete two-day schedule. Keep that horizon selected. Verify the checked fit, then change a record to invalidate it. Reauthenticate and delete disposable accounts after review.

## Try Phase 6

Use the [Report exercise and expected results](phase-6.md#try-it-yourself).

## Verify

From another terminal with the prelude, run the full suite. Keep ports 3100 and 8100 free. Playwright starts and stops its own application processes. Use a dedicated local browser profile and avoid simultaneous dev and test accounts on localhost since cookies do not distinguish ports.

```sh
python3 tools/audit.py
cd backend
uv lock --check
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy app tests
APP_ENV=test DB_TARGET=test uv run --frozen alembic check
uv run --frozen pytest -q --tb=short
cd ../frontend
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
PLAYWRIGHT_HTML_OPEN=never npm run test:e2e -- --reporter=list,html
npx --no-install playwright show-report
```

Expect 139 backend passes, 28 frontend passes and 34 Playwright passes per run. Use the repeated command below for 68 executions. See [offline review](phase-7.md). Review only redacted summaries. No traces, screenshots, video or debug logging for authentication. Do not share cookies, reports with secrets or password manager data. Stop the report, emulator and database with Control-C in their terminals. Do not remove .tools/pgdata as a troubleshooting step.

## Repeat just the Chromium and HTTP checks

With the prelude set, the emulator and PostgreSQL running, databases migrated and no other Playwright run active, run the following from the repository root. The tests own ports 3100 and 8100.

```sh
cd frontend
PLAYWRIGHT_HTML_OPEN=never npm run test:e2e -- --repeat-each=2 --retries=0 --reporter=list,html
npx --no-install playwright show-report
```

Allow about nine minutes, including seven 61-second pauses between authentication-heavy groups to respect the authentication limiter. Confirm a fresh timestamp and sixty-eight passes without skips or retries. In particular, require the mobile account test to sign out, sign back in, restore preferences and delete the account. A previous report stopped at a nonunique text locator. The corrected test selects the exact Sign out button. Do not publish raw test artifacts.

## Troubleshooting

- If initdb reports shmget permission denied or Chromium reports MachPortRendezvousServer permission denied, use a normal permitted Mac Terminal session. Do not disable security settings. If the restriction persists, stop and consult the machine administrator.
- A missing socket means Terminal A is down or the checkout path differs. Confirm the current directory and the server's ready message. A missing relation means the corresponding database needs its migration. Never point tests at development data.
- The health check only verifies the API. Identity routes return 404 in the default disabled mode. Use the exact Terminal C process environment. A 503 can indicate a missing emulator or database. If registration was interrupted after Firebase accepted it, try signing in with the same synthetic credentials before retrying registration. A 429 requires waiting one minute.
- A 403 can indicate a wrong origin or stale CSRF value. Use localhost on port 3000, refresh and reconfirm. A 202 on deletion means access has been revoked but cleanup needs another attempt. Restore both services and restart the same API to run maintenance, or leave it running for the next minute of maintenance.
- Firebase identities disappear on emulator shutdown. PostgreSQL records do not. A failed test or abrupt shutdown can leave synthetic rows. Never match an old profile by email or delete unrelated rows. Review orphaned synthetic records in the isolated database before targeted manual cleanup. Keep the emulator running during persistence checks.
