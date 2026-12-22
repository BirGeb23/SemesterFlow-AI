# Phase 2 verification record

**Pending verification and owner review.** Use [the Mac runbook](local-development.md) to repeat these checks. All identities were synthetic. The API contract ran with a real Firebase Authentication Emulator and an in-memory SQLite test double. The application has no SQLite mode. The same contract also targets PostgreSQL. No database-double result establishes PostgreSQL correctness.

## Results on the feature branch

- Pytest recorded 23 passes and 2 failures. Both failures were PostgreSQL connection errors, in the migration test and the PostgreSQL variant of the identity contract. All eight foundation cases passed.
- Native PostgreSQL 17.12 built. During initdb the runner denied shmget with Operation not permitted. No server socket was created. Online Alembic upgrade could not connect. Offline upgrade and downgrade SQL generation succeeded.
- Vitest recorded 10 passes including all seven foundation cases. Ruff checks and formatting, mypy, ESLint, Prettier, TypeScript, uv lock validation and the Next.js production build passed.
- Playwright recorded 2 passes and 4 failures. The HTTP health/CORS contract and the same-origin proxy, redirect and CSRF contract passed. macOS denied MachPortRendezvousServer registration before the four Chromium scenarios opened a page. The prior Phase 1 report is historical evidence only.
- Registration and sign-in rendered in the in-app browser. No authenticated screenshot or functional browser pass is claimed. A pattern scan of tracked files and generated client JavaScript found no matching credentials. This scan is limited.
- The development-only Firebase CLI dependency tree reported seven moderate npm audit findings involving glob and minimatch. Avoid forcing a breaking downgrade. Review compatible upstream updates before broader use.

## Acceptance checklist

Pass describes the stated test scope. Partial requires additional verification. Blocked indicates that the required environment prevented execution.

| Check | Result | Evidence or remaining check |
| --- | --- | --- |
| 01 Clean PostgreSQL setup and migration | Blocked | Run initdb, database creation and upgrade on all three targets |
| 02 Tables, keys, indexes and checks | Partial | Reviewed generated DDL. Verify live schema |
| 03 Repeat identity provisioning | Partial | Same account and preferences after login with database double |
| 04 Transaction rollback | Partial | Invalid break rolls back in test double. Repeat with PostgreSQL |
| 05 Test database isolation | Partial | Environment guards passed. Verify disposable schema rollback |
| 06 Registration and login | Pass | Emulator REST and API contract, including duplicate and wrong password |
| 07 Invalid identity evidence | Pass | Mismatched UID, expired and malformed provider evidence rejected |
| 08 Protected resources | Partial | Anonymous HTTP redirect and API rejection passed. Browser redirect pending |
| 09 Session creation and rotation | Pass | Digest stored, new cookie issued and old session denied |
| 10 Logout and revocation | Pass | Replayed cookie rejected and disabled identity remained denied |
| 11 Idle and absolute cutoffs | Pass | Injected times at two and 24 hours including recent activity |
| 12 Emulator isolation | Pass | Invalid environment combinations and production emulator rejected |
| 13 Cross-user reads | Partial | Distinct accounts, owner-only routes and isolation passed with test double |
| 14 Cross-user writes | Partial | Foreign fields and other-account confirmation rejected. Repeat on PostgreSQL |
| 15 CSRF and cookies | Pass | Missing proof, wrong Origin, HTTPS Secure, HttpOnly and SameSite checked |
| 16 Data minimization | Partial | Schema, redacted validation, credential pattern and emulator log checks. Review real database output |
| 17 Account deletion | Partial | Confirmation and recent matching identity enforced. Live storage check pending |
| 18 Interrupted deletion | Pass | Mocked provider and local deletion failures, denied access and maintenance retry |
| 19 Profile and preference persistence | Partial | Emulator API round trip passed with test double. Live durability required |
| 20 Invalid preferences | Pass | Invalid zone, zero break and inverted durations rejected |
| 21 Reload after changes | Blocked | Run Chromium account lifecycle |
| 22 Expired session UX | Partial | API cutoffs tested. Verify browser redirects on next protected request |
| 23 Keyboard and mobile | Blocked | Run both account and foundation browser scenarios |
| 24 Automated API and UI tests | Partial | 23 of 25 Pytest, 10 of 10 Vitest |
| 25 Chromium authentication | Blocked | Anonymous and invalid cookie redirects, registration through deletion |
| 26 Foundation regression | Partial | Unit tests and HTTP passed. Keyboard recheck and mobile retry blocked |
| 27 Static checks | Pass | Lint, formatting and type checks in both applications |
| 28 Production build | Pass | Next.js generated the application and proxy |
| 29 Reproducible setup | Partial | Locked dependencies and emulator tested. Complete clean Mac run required |
| 30 Review and approval | Pending | Keep the feature PR unmerged until verification and explicit approval |

## Manual verification after automation

Use separate browser profiles for two invented accounts. Confirm different settings after sign-out and sign-in. Restart FastAPI without stopping PostgreSQL or the emulator and verify saved values. With one session idle for two hours, request a protected page and verify return to sign-in. Delete one account after reauthentication and verify the other still works. Delete both test accounts before stopping the emulator. Record counts and redacted errors only. Production identity, export policy and real student onboarding require separate review.
