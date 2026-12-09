# Requirement traceability

This checklist maps all three pages of the supplied **Online Railway Booking System: Django Outline** to the implementation and its verification. It records scope and evidence locations; the final handoff records the actual test and deployment results.

## Foundation and specified stack

| Outline requirement | Implementation / evidence |
| --- | --- |
| Django with server-rendered templates | `config/`, five domain apps, `templates/`, and `static/`. No separate frontend framework replaces the specified stack. |
| Hosted Postgres | `DATABASE_URL`, `dj-database-url`, Psycopg, Vercel/Neon configuration. Local SQLite fallback is limited to development and tests. |
| Django built-in authentication | `accounts.User` extends `AbstractUser`; Django login/logout views, sessions, password hashing, and validators. |
| Customer, rep, and admin roles | `accounts.User.Role`, `effective_role`, and server-side `role_required` checks. |
| Merge customer/employee identities before first migration | One `AUTH_USER_MODEL = 'accounts.User'`; no separate employee password table. |
| Config/accounts/trains/bookings/support/reports layout | Matching application directories and names. |
| Initial models and migrations | Checked-in migrations for the custom user and domain models. `makemigrations --check --dry-run` detects drift. |
| Base template, styling, navigation | Shared `templates/base.html`, responsive static styles, and role-aware navigation. |
| Sample stations, lines, schedules | `seed_railway` management command and rolling schedule generation. |
| Repository and branch rules | GitHub repository, PostgreSQL CI workflow, and saved main-branch ruleset. The verification record documents the account-plan and repository-visibility conditions affecting enforcement. |
| Vercel serverless hosting | `config/wsgi.py`, `vercel.json`, `pyproject.toml`, environment configuration, and deployment handoff. |

## Person 1: accounts, support, testing, documentation

| Requirement | Implementation / verification |
| --- | --- |
| Customer registration | `accounts.forms.RegistrationForm`; unique email check, password validation, customer-only role assignment. Account tests verify posted privilege fields are ignored. |
| Login and logout | Django `LoginView` and `LogoutView`; logout requires POST. |
| Post questions | Customer-only question creation; author comes from the session. |
| Search and browse questions | Authenticated question list, body/title/reply text search, unanswered filter, pagination, and detail pages. |
| Representatives reply | Rep-only POST endpoint; reply author comes from the session. |
| Admin add/edit/delete representatives | Admin-only forms and confirmation flow. Accounts with protected history are deactivated so historical replies remain intact. |
| Shared styling and navigation | Base template plus per-role pages and shared form/table patterns. |
| Tests and documentation | Domain test modules, CI checks, this traceability document, and demonstration guide. |

## Person 2: schedules and operations

| Requirement | Implementation / verification |
| --- | --- |
| Search by origin, destination, date | Customer schedule search filters the actual boarding/departure stop and requested travel date. |
| Sort results | Search-page sort options order matching services. |
| View stops and fares | Schedule detail and common `get_journey` pricing/time function. |
| Rep add/edit/delete schedules | Representative operations views and forms. Schedule mutation is protected when reservation history exists. |
| Add trains, stations, and lines | Representative operations forms for each model and ordered line stops. |
| Schedules by station | Representative station timetable view. |
| Sample data | Idempotent `seed_railway` command. |
| Daily generation | Protected `/trains/cron/generate/` endpoint, 09:00 UTC daily Vercel Cron configuration, rolling 14-day generation. |
| Shared booking handoff | `trains.services.get_journey(schedule, origin, destination)` returns stop times, distance in segments, and server-calculated fare. |

## Person 3: bookings and reports

| Requirement | Implementation / verification |
| --- | --- |
| One-way booking | Reservation with an outbound ticket, calculated on the server. |
| Round-trip booking | Outbound and return tickets created atomically; same line, reversed route/direction, later return required. |
| View current and past reservations | Customer-owned reservation list/detail views retain booking history. |
| Cancel reservation | Owner-only POST cancellation before departure, with retained history. |
| Rep list customers by line and date | Representative passenger report with transit-line/date filters. |
| Admin monthly sales | Monthly sales aggregates from reservation/ticket data. |
| Reservations and revenue by line | Transit-line reporting with count and fare totals. |
| Reservations and revenue by customer | Customer reporting with count and fare totals. |
| Best customer | Highest-spending customer reporting, excluding cancelled sales. |
| Top five lines | Top five lines ranked by distinct confirmed reservation count, then revenue and line name. |
| Vercel and database | Hosted PostgreSQL configuration, migrations, environment variables, Django deployment files, and health check. |

## Business and rewrite rules

| Rule | Enforcement / regression evidence |
| --- | --- |
| Segment fare = base fare / (total stops - 1) × stops travelled | Shared journey function uses `Decimal`; segment counts follow stop order. |
| Child 25%, senior 35%, disabled 50% discounts | Server-side ticket pricing; values are validated choices. |
| Consistent currency rounding | Money is rounded to cents with `ROUND_HALF_UP`. |
| Return on same line, opposite direction, after arrival | Booking service validates both legs before writing the reservation. |
| Edit/delete only schedules with no reservations | Schedule views/services reject any reservation history; locks coordinate with booking. |
| Cancel only before departure | Booking cancellation compares authoritative ticket departure with the current time. |
| Prevent browser fare tampering | Submitted fare values cannot replace server-calculated values. |
| Check login and reservation ownership on cancellation | Authentication/role checks plus owner-filtered reservation lookup. |
| Prevent partial bookings | `transaction.atomic()` around reservation/ticket creation. |
| Hash passwords | Django's password APIs; regression test checks plaintext is not stored. |
| No real employee SSNs | No SSN field is collected or stored. |
| Avoid schedule generation on database connect | Explicit authenticated cron endpoint and management command, no connection hook. |
| Generate several days ahead | At least 14 days, idempotent line/departure/direction keys. |
| Original-code reuse and attribution | Written from scratch in Django; architecture documentation credits the outline and reference repository. |

## Verification commands

```powershell
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.venv\Scripts\python.exe manage.py test --settings=config.test_settings
.venv\Scripts\python.exe manage.py check --deploy
```

Production verification should confirm `/health/` reports a connected database, each role can complete its intended workflow, booking creates persisted tickets with the displayed server price, an unprivileged account cannot access employee functions, and a cron request without the bearer token is rejected. See the demo guide for the walkthrough.

The checked-in CI workflow uses a PostgreSQL 17 service and `--settings=config.ci_settings` on Python 3.12/3.13. The local command above intentionally uses isolated SQLite test settings. Bootstrap requires the corresponding private `DEMO_*_PASSWORD` environment variable before creating any missing demo account, preflights before writes, and never resets an existing password.
