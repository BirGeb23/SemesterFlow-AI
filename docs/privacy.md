# Local identity and storage policy

Phases 2 through 7A use synthetic data exclusively. Use invented addresses at example.test and unique throwaway passwords. No real accounts, student data, analytics, cloud projects, exports of emulator state or backups. The unauthenticated emulator must stay on a trusted single-user machine, bound to loopback. Stop it after use. It keeps its own test identities in memory until deletion or shutdown. Resetting it will orphan local profiles, so use disposable development data.

## Collection and retention

- The browser sends credentials to FastAPI for immediate forwarding to the local Firebase Authentication Emulator. Never log or persist passwords in SemesterFlow. Discard provider ID and refresh tokens after the exchange. Never persist a raw session value server-side. No credentials in URLs, error payloads, telemetry, test traces or screenshots.
- PostgreSQL holds internal UUID, Firebase UID, time zone, account state, planning revision, timestamps, study preferences and session metadata. No email copy, name, university, grades, medical information or institutional identifiers. Also store owner-scoped synthetic term, course and task titles, dates, estimates, prerequisites, work durations, availability, submission keys and original payload digests. Avoid personal titles and reasons for absence. Archiving retains these records. Account erasure cascades through the entire graph. Keep profile and preferences while active. Delete synthetic test records after each test or suite, including provider records.
- Issue an opaque HttpOnly session for up to 24 hours with a two-hour idle limit. Store only its digest. Invalidate immediately on logout, rotation, expiry or account deletion. Purge expired or revoked records within 24 hours of invalidation. Run cleanup on startup and hourly while serving, and manually after downtime. A stopped database cannot process cleanup until restart.
- Operational output is for local troubleshooting only. Do not retain logs by default. If captured, redact sensitive data and remove within seven days. Do not persist form bodies or screenshots containing credentials. No production data until separate approval of retention, recovery, backups and provider policy.

## Offline disclosures

Use synthetic examples. Raw paste bytes stay in request memory. Normalized, redacted blocks live in one process for up to 30 minutes. Reviewed candidate quotes can reproduce short synthetic passages and expire within 24 hours. Never include personal information. Automated masking is incomplete. Selected rows leave minimal confirmation receipts linked to their owner. Purging removes draft evidence, account deletion cascades to both new tables. There is no external transmission. Future local deletion cannot guarantee removal of any provider safety records. See [the retention contract](phase-7.md).

## Scheduling retention

Store only owner-specific IDs, planning constraints, relevant timestamps, estimates, balances, digests and allocation details. Never include titles, email addresses, credentials or provider payloads in snapshots. Runtime session cookies remain HttpOnly. Do not retain scheduling inputs in browser storage or diagnostic artifacts. Drafts expire after at most 30 minutes. The existing local maintenance cycle purges expired drafts seven days after expiry and rejected versions seven days after rejection. Their replay keys expire with those rows. Active and superseded versions and their decision receipts remain until owner erasure. Academic deletion is restricted while a study session references the work. Archival retains history.

## Deletion

The student must reauthenticate with the same Firebase identity and confirm permanent deletion. First commit a restricted deletion-pending state and revoke all sessions. Then delete the provider account and finally remove the PostgreSQL user and dependent records. A missing provider account counts as already removed. A failed step after restriction leaves the account inaccessible and eligible for an idempotent cleanup retry on the next maintenance cycle. Never recreate a pending account. Keep pending records only until successful reconciliation. A provider outage may extend this period. No automatic deletion of active records. No other student's records may be affected.
