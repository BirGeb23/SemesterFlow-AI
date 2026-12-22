# Local identity and storage policy

Phase 2 is a synthetic-only development exercise. Use invented addresses at example.test and unique throwaway passwords. No real accounts, student data, analytics, cloud projects, exports of emulator state or backups. The unauthenticated emulator must stay on a trusted single-user machine, bound to loopback. Stop it after use. It keeps its own test identities in memory until deletion or shutdown. Resetting it will orphan local profiles, so use disposable development data.

## Collection and retention

- The browser sends credentials to FastAPI for immediate forwarding to the local Firebase Authentication Emulator. Never log or persist passwords in SemesterFlow. Discard provider ID and refresh tokens after the exchange. Never persist a raw session value server-side. No credentials in URLs, error payloads, telemetry, test traces or screenshots.
- PostgreSQL holds only internal UUID, Firebase UID, time zone, account state, planning revision, timestamps, study preferences and session metadata. No email copy, name, university, grades, medical information or institutional identifiers. Keep profile and preferences while active. Delete synthetic test records after each test or suite, including provider records.
- Issue an opaque HttpOnly session for up to 24 hours with a two-hour idle limit. Store only its digest. Invalidate immediately on logout, rotation, expiry or account deletion. Purge expired or revoked records within 24 hours of invalidation. Run cleanup on startup and hourly while serving, and manually after downtime. A stopped database cannot process cleanup until restart.
- Operational output is for local troubleshooting only. Do not retain logs by default. If captured, redact sensitive data and remove within seven days. Do not persist form bodies or screenshots containing credentials. No production data until separate approval of retention, recovery, backups and provider policy.

## Deletion

The student must reauthenticate with the same Firebase identity and confirm permanent deletion. First commit a restricted deletion-pending state and revoke all sessions. Then delete the provider account and finally remove the PostgreSQL user and dependent records. A missing provider account counts as already removed. A failed step after restriction leaves the account inaccessible and eligible for an idempotent cleanup retry on the next maintenance cycle. Never recreate a pending account. Keep pending records only until successful reconciliation. A provider outage may extend this period. No automatic deletion of active records. No other student's records may be affected.
