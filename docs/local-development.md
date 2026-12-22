# Phase 2 on a Mac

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

Expect revision 0001. The database names are semesterflow_dev, semesterflow_test and semesterflow_e2e respectively. Never downgrade the development database to test a migration. The migration test upgrades, downgrades and reapplies the revision on an empty temporary schema in semesterflow_test and rolls back. Inspect offline DDL with `uv run --frozen alembic upgrade head --sql` in backend. This does not execute it.

**Terminal D** starts Next.js.

```sh
curl -i http://127.0.0.1:8000/api/v1/health
cd frontend
npm run dev
```

Open [localhost](http://localhost:3000/) and check for Connected. Visit Create account with a unique invented address ending in @example.test and a disposable 12–128 character password. Decline password saving. Change the time zone to Africa/Addis_Ababa, save it, change the required break to 15 and save preferences. Reload, sign out, sign in, and check both values. Under Delete account re-enter the same credentials and type DELETE. Verify the profile is inaccessible. Delete synthetic accounts before stopping Firebase. Stop the web and API processes you started with Control-C before rebuilding. Leave unrelated listeners alone. Keep A and B running for tests.

## Verify

From another terminal with the prelude, run the full suite. Keep ports 3100 and 8100 free. Playwright starts and stops its own application processes. Use a dedicated local browser profile and avoid simultaneous dev and test accounts on localhost since cookies do not distinguish ports.

```sh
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

Expect 28 backend passes, 10 frontend passes and 6 Playwright passes for one run. Use `--repeat-each=2` for 12 Playwright executions. Review only redacted summaries. No traces, screenshots, video or debug logging for authentication. Do not share cookies, reports with secrets or password manager data. Stop the report, emulator and database with Control-C in their terminals. Do not remove .tools/pgdata as a troubleshooting step.

## Repeat just the Chromium and HTTP checks

With the prelude set, the emulator and PostgreSQL running, databases migrated and no other Playwright run active, run the following from the repository root. The tests own ports 3100 and 8100.

```sh
cd frontend
PLAYWRIGHT_HTML_OPEN=never npm run test:e2e -- --reporter=list,html
npx --no-install playwright show-report
```

Confirm a fresh timestamp and six passes without skips or retries. In particular, require the mobile account test to sign out, sign back in, restore preferences and delete the account. A previous report stopped at a nonunique text locator. The corrected test selects the exact Sign out button. Do not publish raw test artifacts.

## Troubleshooting

- If initdb reports shmget permission denied or Chromium reports MachPortRendezvousServer permission denied, use a normal permitted Mac Terminal session. Do not disable security settings. If the restriction persists, stop and consult the machine administrator.
- A missing socket means Terminal A is down or the checkout path differs. Confirm the current directory and the server's ready message. A missing relation means the corresponding database needs its migration. Never point tests at development data.
- The health check only verifies the API. Identity routes return 404 in the default disabled mode. Use the exact Terminal C process environment. A 503 can indicate a missing emulator or database. If registration was interrupted after Firebase accepted it, try signing in with the same synthetic credentials before retrying registration. A 429 requires waiting one minute.
- A 403 can indicate a wrong origin or stale CSRF value. Use localhost on port 3000, refresh and reconfirm. A 202 on deletion means access has been revoked but cleanup needs another attempt. Restore both services and restart the same API to run maintenance, or leave it running for the next hourly cycle.
- Firebase identities disappear on emulator shutdown. PostgreSQL records do not. A failed test or abrupt shutdown can leave synthetic rows. Never match an old profile by email or delete unrelated rows. Review orphaned synthetic records in the isolated database before targeted manual cleanup. Keep the emulator running during persistence checks.
