# Verification record

Verified December 7, 2026 (America/New_York).

## Deployment

- Application: https://railway-booking-django.vercel.app
- Platform: Vercel, `sid-15cc/railway-booking-django`.
- Environment: production, READY. The handoff records the final deployment ID and source commit.
- Database: dedicated Neon Postgres resource `railway-booking-db`, free plan, US East.
- All initial migrations applied. Sample data: 17 stations, 3 transit lines, 4 trains, 540 generated schedules, 8 demo reservations, and answered support examples.
- All three demonstration roles are active. Credentials are supplied separately, outside the repository.
- Explicit `.vercelignore` exclusions keep environment files, local access credentials, local databases, caches, and generated static output out of deployment inputs. Demo passwords were rotated after verifying the source bundle.

## Automated checks

| Check | Observed result |
| --- | --- |
| Full PostgreSQL suite | 56 tests passed; no skips; temporary test database removed cleanly. |
| Isolated SQLite suite | 55 passed; the PostgreSQL-only concurrency test skipped. |
| Migration drift | No changes detected. |
| Django production checks | No issues, zero silenced checks. |
| Dependency compatibility | No broken requirements. |
| Static collection | Application, ticket, and admin static assets collected successfully; Vercel build completed. |
| Production health | Public HTTP 200, database connected. |
| Vercel error logs | No error records in the checked 20-minute window after deployment. |

## Complete user flows

Browser verification used the real app and its hosted database. A temporary customer registered, searched New Brunswick to New York Penn, selected a later reverse-direction return, received the child discount, and confirmed a $24 round trip ($12 per leg). Both tickets appeared in the reservation. Cancellation changed the reservation to Cancelled and invalidated travel.

Additional HTTPS form tests against the production URL used actual CSRF cookies and verified:

- All three demo accounts sign in and reach their assigned workspaces.
- Customer reservation pages, representative operations/station timetable/passenger roster, and administrator reports/representative management return successful responses.
- A disability-discounted booking persists the server-calculated price despite a forged browser fare, issues its ticket, and can be cancelled before departure.
- A customer question and representative reply both persist in Postgres.
- Cron without authorization returns HTTP 401. Authorized repeated generation succeeds with zero duplicate schedules.

The test suite separately covers denied role/ownership access, invalid returns, discounts, atomic rollback, full trains, schedule history protection, reports, representative CRUD, bootstrap idempotency, and concurrent last-seat requests.

Temporary QA accounts and records are removed during final handoff. Sample customer history remains available for demonstrating reports and current/past bookings.
