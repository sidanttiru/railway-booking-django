# Verification record

Application verified December 7, 2026; repository and CI setup verified December 8, 2026 (America/New_York).

## Repository and continuous integration

- Private repository: https://github.com/sidanttiru/railway-booking-django
- The source is pushed to `main`, and the Vercel project is connected to this repository for automatic deployments.
- The `Django checks` workflow passed in GitHub Actions on Python 3.12 and 3.13 using PostgreSQL 17.
- Saved ruleset: `Main branch review and CI`, targeting the default branch (`main`), with one required approval, stale-review dismissal, conversation resolution, both Python test checks, up-to-date branches, and blocks on force pushes and branch deletion.
- GitHub reports that rulesets will not be enforced on this private repository under the current account plan until it is moved to a GitHub Team organization. The ruleset is saved, but enforcement is unavailable under that plan. No paid upgrade or repository visibility change was made.

## Deployment

- Application: https://railway-booking-django.vercel.app
- Platform: Vercel, `sid-15cc/railway-booking-django`.
- Environment: production, READY. The handoff records the final deployment ID and source commit.
- Database: dedicated Neon Postgres resource `railway-booking-db`, free plan, US East.
- All initial migrations applied. Initial sample data: 17 stations, 3 transit lines, 4 trains, 540 generated schedules, 8 demo reservations, and answered support examples.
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

## Final-deliverable review - December 9, 2026

The final review used the team's supplied seven-item submission checklist and confirmed the three contribution assignments with the team.

| Deliverable/check | Observed result |
| --- | --- |
| Public application and database | Homepage HTTP 200; `/health/` returned `status: ok` and `database: connected`. |
| Demo login details | All three passwords in the separate private access file matched the active accounts; each account signed in over HTTPS and reached its role-specific workspace with HTTP 200. |
| ER diagram | One-page PDF contains all 11 application entities corresponding to the 14 model foreign keys. Surrounding headings, legend and notes were removed while preserving vector paths and selectable labels. |
| SQL schema | `schema.sql` recreated 20 tables, 106 columns, 180 constraints and 73 indexes in an isolated PostgreSQL schema. These definitions matched the actual hosted database. The temporary schema was rolled back after comparison. The snapshot contains no application records or credentials. |
| README sections | Includes purpose/audience, local setup, database reads/writes and booking transaction, the three-person team's additional-feature applicability, and the requested AI-use disclosure. |
| Fresh local setup | In a separate local directory: environment helper, migrations, sample-data bootstrap, Django checks and migration-drift check passed. All three generated local demo logins and their workspaces passed; sample data was present. This quick-start check used the documented local SQLite fallback. |
| Local regression suite | 56 tests discovered; 55 passed and the PostgreSQL-only concurrency test was skipped under isolated SQLite settings. The earlier complete PostgreSQL result is recorded above. |
| Team contribution summary | `docs/team-contributions.md` contains one paragraph each for Sidant, Irving and Akshay, using the assignments confirmed by the team. |
| Presentation slides | The team reported that its slides are available separately. Their PDF was not inspected in this review. |

The `final` Git tag identifies the completed README/contribution revision used for the final demonstration. Demo passwords are supplied separately for Canvas and remain outside the repository.
