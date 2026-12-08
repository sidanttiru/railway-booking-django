# Online Railway Booking System

A complete Django railway booking application with server-rendered pages for customers, railway representatives, and administrators. The project implements the supplied **Online Railway Booking System: Django Outline** across all three work assignments.

Live application: **https://railway-booking-django.vercel.app**. Demo credentials are supplied separately in `../ACCESS.md` and are excluded from version control and source archives.

## Stack

- Python 3.13 and Django 5.2 LTS.
- Django templates, HTML, CSS, and a small amount of progressive browser behavior.
- Django's session authentication and password hashing, with one custom user model and a `customer`, `rep`, or `admin` role.
- Hosted PostgreSQL for deployment, using the Neon integration on Vercel. `dj-database-url` and Psycopg provide the database connection.
- Vercel's Django serverless runtime, CDN-served static assets, and a daily protected Vercel Cron job.
- WhiteNoise for static-file compatibility and `python-dotenv` for local environment loading.

SQLite is a convenience fallback for local development and isolated tests. Production on Vercel requires a hosted PostgreSQL URL and will fail configuration if one is missing. The project does not use a browser-only mock database.

## Features by role

| Role | Capabilities |
| --- | --- |
| Customer | Register, sign in, sign out; search and sort schedules by origin, destination, and date; inspect stops and fares; book one-way or valid round trips; view current and past reservations; cancel eligible reservations; post, search, and browse support questions. |
| Representative | Add trains, stations, and transit lines; add, edit, and delete eligible schedules; inspect services at a station; reply to customer questions; list customers by transit line and date. |
| Administrator | Add, edit, delete, and deactivate representative accounts; review monthly sales, reservation and revenue totals by line or customer, best customers, and the top five transit lines. |

Authorization is checked on the server for every protected action. A superuser is treated as an application administrator. Registering through the customer page cannot grant employee privileges.

No external payment gateway is required by the outline. A confirmed reservation records the fare and issues its ticket; no real card is charged or requested.

## Run locally on Windows

Run these commands from the project directory in PowerShell. Use an installed Python 3.13 interpreter; the `py -3.13` launcher selects it explicitly.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env.local
```

Edit `.env.local` before deploying. For local-only development, leave `DATABASE_URL` blank to use the SQLite fallback. For a hosted database, put the provider's PostgreSQL connection URL in `DATABASE_URL`; preserve its TLS connection options. Keep this file private and outside version control.

For a fresh installation, choose distinct strong demo passwords and set `DEMO_CUSTOMER_PASSWORD`, `DEMO_REP_PASSWORD`, and `DEMO_ADMIN_PASSWORD` in the private `.env.local` file before running `bootstrap_demo`. That command creates the usernames `customer`, `rep`, and `admin`, then loads railway and booking demonstration data plus two answered support questions. It does not print passwords or reset existing account passwords. If a password for a new demo account is missing, it stops before making changes; passwords are unnecessary for accounts that already exist. Use Django's `changepassword <username>` command when you explicitly want to replace an existing password. The delivered installation already has generated access credentials in the sibling `ACCESS.md` file.

```powershell
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_railway
.venv\Scripts\python.exe manage.py bootstrap_demo
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Sample services cover a rolling period ahead, so select a current or future date. The sample network includes ordered station stops and services in both directions.

The delivered demo credentials are in the sibling `ACCESS.md` file provided with the project. They are generated during setup and are not hard-coded into this README or the application. New customers can also create their own accounts. The demo bootstrap command is for sample accounts and data; use distinct private passwords for a long-lived installation.

For an administrator account outside the demo, use Django's interactive command:

```powershell
.venv\Scripts\python.exe manage.py createsuperuser
```

## Environment

`.env.example` lists the supported settings. The essential hosted settings are:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Hosted PostgreSQL connection URL; `POSTGRES_URL` is also accepted as a fallback. |
| `DATABASE_URL_UNPOOLED` | Optional direct PostgreSQL connection for CI/test database lifecycle operations. The application uses the pooled URL. |
| `DJANGO_SECRET_KEY` | Private, high-entropy Django signing key. Required on Vercel. |
| `DJANGO_DEBUG` | Use `0` in deployed environments. |
| `DJANGO_ALLOWED_HOSTS` | Optional comma-separated custom hostnames. Vercel application hosts and local development hosts are already supported. |
| `CSRF_TRUSTED_ORIGINS` | Optional comma-separated HTTPS origins for custom domains. |
| `CRON_SECRET` | Private bearer token used to authorize daily schedule generation. |
| `DEMO_CUSTOMER_PASSWORD`, `DEMO_REP_PASSWORD`, `DEMO_ADMIN_PASSWORD` | Optional local/bootstrap-only passwords for first creation of the three demo users. Keep them private; the running application does not need them after setup. |

Vercel supplies `VERCEL=1`. Deployed cookies use HTTPS, Django checks CSRF tokens on form submissions, and password validators apply to account creation and representative password changes. Employee Social Security numbers are not collected or stored.

## Business rules

- **Segment fare:** `line base fare / (total schedule stops - 1) * segments traveled`. The common `trains.services.get_journey(schedule, origin, destination)` function returns the authoritative segment fare and boarding/alighting times.
- **Money:** use `Decimal` and round monetary values to cents with `ROUND_HALF_UP`. Discounts are child 25%, senior 35%, and disabled 50%; adult tickets receive no discount. The server calculates the final ticket fare independently of submitted browser fields.
- **Round trips:** the return must be on the same transit line, in the opposite direction, from the outbound destination to its origin, and depart after the outbound arrival. Both legs are written in one atomic database transaction.
- **Schedule changes:** schedules with any reservation history cannot be edited or deleted, including schedules whose reservations have been cancelled. Booking and schedule editing coordinate database locks to preserve this rule under concurrent requests.
- **Cancellation:** an authenticated customer can cancel only their own reservation before its first booked departure. A departed trip cannot be cancelled. Cancellation retains the reservation and ticket records for history.
- **Reports:** cancelled reservations are retained for audit/history and excluded from active sales and revenue totals. Top lines are ranked by distinct confirmed reservation count, with revenue and line name breaking ties. Best customer is ranked by revenue, with reservation count and username breaking ties. The report pages identify their filters and aggregation period.
- **Capacity:** booking enforces available train capacity; availability is checked again when the reservation is committed.

## Schedule generation

`vercel.json` schedules `/trains/cron/generate/` once each day at **09:00 UTC**. The endpoint requires `Authorization: Bearer <CRON_SECRET>` and is not a public schedule-management shortcut. Keep `CRON_SECRET` configured in Vercel so Vercel Cron can authenticate.

Generation is idempotent: a repeated invocation does not create another service for the same line, departure, and direction. It maintains at least 14 days of services ahead for active lines that have valid ordered stops. It runs from the endpoint rather than on application startup or database connection. This makes it suitable for a serverless runtime.

## Tests and checks

```powershell
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.venv\Scripts\python.exe manage.py test --settings=config.test_settings
```

The test settings use an isolated in-memory database and fast test-only password hashing. They do not mutate the configured hosted database. Tests cover authentication and role boundaries, server-calculated fares, discounts, round-trip constraints, transactional booking behavior, reservation ownership and cancellation deadlines, schedule protection, support posting/replies/search, reporting, and cron authorization/idempotence.

The delivered version passed all **56 tests on hosted Postgres**, including the competing last-seat booking test, with clean test database teardown. For PostgreSQL testing, use `--settings=config.ci_settings`; this creates and removes a separate `test_` database, preferring `DATABASE_URL_UNPOOLED` when available. The GitHub workflow runs against a disposable PostgreSQL service.

Before deployment, also check production configuration with the real hosted environment loaded:

```powershell
.venv\Scripts\python.exe manage.py check --deploy
```

Record the actual results from the delivered build in the handoff; the commands above remain available for repeat verification. The CI workflow under `.github/workflows/` runs on Python 3.12 and 3.13 with a PostgreSQL 17 service. It uses `python manage.py test --settings=config.ci_settings` to exercise PostgreSQL behavior, while `config.test_settings` keeps local tests isolated in SQLite.

## Deploy on Vercel

1. Link the project to the intended Vercel account and project. The local `.vercel/` directory is ignored and contains account-specific linkage, not reusable credentials.
2. Provision a hosted PostgreSQL database, such as Neon through the Vercel Marketplace, and connect it to the project.
3. Configure the private `DATABASE_URL`, `DJANGO_SECRET_KEY`, and `CRON_SECRET` settings, and set `DJANGO_DEBUG=0`.
4. Pull the intended environment to `.env.local` before running database commands. Run `migrate`, `seed_railway`, and, when a demonstration is desired, `bootstrap_demo` once against that database. Application startup does not run migrations or seed data.
5. Deploy the Django project using the checked-in `vercel.json` and `pyproject.toml`. Vercel detects `manage.py` and `config.wsgi.application`; static files are collected and served through the platform.
6. Verify `/health/`, sign in as each role, complete the booking/support/operations/reporting demonstration, and confirm the cron path rejects unauthenticated requests.

Do not commit `.env.local`, database dumps, generated credential files, or Vercel tokens. The final deployment URL and observed verification status are provided with the delivered project.

## Project structure

```text
config/       settings, URLs, WSGI entrypoint, home and health views
accounts/     custom user, registration, role checks, representative management
trains/       stations, trains, transit lines, stops, schedules, journey pricing, generation
bookings/     reservations, tickets, atomic booking and cancellation
support/      customer questions, representative replies, search
reports/      representative passenger lists and administrator sales reports
templates/    server-rendered page templates
static/       application styles and assets
docs/         requirement traceability and demonstration guide
```

## Repository and contribution rules

Use `main` for reviewed, passing changes. Work on a focused branch such as `feature/schedule-search`, keep secrets out of every commit, and submit a pull request with the problem, final behavior, and relevant test results. Require the CI check and at least one reviewer before merging; disallow force pushes and deletion of `main`. Use separate migrations for later schema changes and review data compatibility before deploying them.

These are the project's branch/PR rules. A repository owner must enable matching branch protection or a ruleset on the hosting service for remote enforcement; a checked-in policy alone cannot enforce provider settings.

## Attribution and further reading

This is a new Python/Django implementation. The feature and schema requirements reference the supplied outline and [anthony-paulino/Transit-App](https://github.com/anthony-paulino/Transit-App); no Java/JSP source code was copied into this project. Follow the course's attribution requirements when submitting the work.

- [Django deployment on Vercel](https://vercel.com/docs/frameworks/full-stack/django)
- [Vercel Cron Jobs](https://vercel.com/docs/cron-jobs)
- [Django documentation](https://docs.djangoproject.com/en/5.2/)

See [the requirement checklist](docs/requirements-checklist.md) for implementation traceability and [the demo guide](docs/demo-guide.md) for a walkthrough of all three roles.
