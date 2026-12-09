# Railwise

An online railway booking system built with Django and PostgreSQL.

**Live app:** https://railway-booking-django.vercel.app

## What the app does and who it is for

Railwise is for passengers booking regional train journeys, representatives handling schedules and support, and administrators reviewing sales and managing representative accounts. The sample network contains 17 stations across 3 lines.

- **Customers** search trains, check stops and fares, book one-way or round trips, and cancel trips that have not departed.
- **Customer representatives** answer questions, manage eligible schedules and network assets, and view passenger rosters.
- **Administrators** manage representatives and review sales and revenue reports.

We rebuilt the Transit-App business domain from an older JSP, Java/JDBC and MySQL project in Django. The domain features and business rules carry over, with one custom user model and fixes to fare validation, cancellation authorization, partial bookings, password storage and schedule generation. The [fixes table](#fixes-over-the-original) lists these changes.

### Demo accounts

| Role | Username | Password |
|---|---|---|
| Customer | `customer` | Supplied separately with the Canvas submission |
| Customer representative | `rep` | Supplied separately with the Canvas submission |
| Administrator | `admin` | Supplied separately with the Canvas submission |

The hosted demo uses fictional sample data. Private login details are in the separate `ACCESS.md` deliverable, outside this repository. Database credentials and service secrets are not demo-account passwords and are never included in the submission source.

## Features by role

| Role | Can do |
|---|---|
| Customer | Register, log in and log out. Search trains by origin, destination and date, and sort results. View stops and fares. Book one-way or round trips with passenger discounts. View current and past reservations and cancel eligible trips. Post, search and browse support questions. |
| Customer representative | Reply to questions. Add, edit and delete eligible schedules. Add trains, stations, lines and ordered line stops. View schedules by station and customers booked on a transit line for a date. |
| Administrator | Add, edit and delete representative accounts. View monthly sales, reservations and revenue by line or customer, the best customer, and the top five lines. |

## Behind the product

### Database design

- [ER diagram](Railwise_ER_Diagram.pdf): 11 application entities and 14 foreign-key relationships. Django's framework tables are omitted from the drawing.
- [schema.sql](schema.sql): the structure of the actual hosted PostgreSQL database, including the application and Django framework tables.

Production data is stored in Neon PostgreSQL. Customers, representatives and administrators share `accounts_user`; its `role` field distinguishes their application permissions. Reservations contain tickets, schedules contain ordered stop snapshots, and support questions contain replies.

Examples of constraints present in `schema.sql`:

| Constraint | Rule |
|---|---|
| `train_positive_capacity` | `CHECK (capacity >= 1)` |
| `line_positive_fare` | `CHECK (base_fare > 0)` |
| `unique_line_stop_sequence` | `UNIQUE (line_id, sequence)` |
| `unique_line_departure_direction` | `UNIQUE (line_id, departure, direction)` |
| `one_ticket_per_booking_leg` | `UNIQUE (reservation_id, leg)` |
| `ticket_arrives_after_departure` | `CHECK (arrival > departure)` |

The SQL snapshot contains DDL only, without application records, credentials or migration-history rows. It can recreate the structure in an empty PostgreSQL database/schema. For normal application installation, use Django migrations rather than importing the snapshot; models and migrations remain the source of truth.

### Where the app reads from the database

The server uses Django's ORM to query the database and render the returned data into HTML templates.

| Workflow | What it reads | Implementation |
|---|---|---|
| Homepage and train search | Stations, lines, schedules, trains and ordered stops, filtered by origin, destination and travel date | `config/views.py`, `trains/views.py` |
| Schedule detail and fare calculation | Stop snapshots, departure/arrival times, line fare and segment order | `trains/views.py`, `trains/services.py:get_journey()` |
| My journeys | The signed-in customer's reservations and tickets, joined with schedules, stations and lines | `bookings/views.py` |
| Help and support | Questions, authors and representative replies, including text search | `support/views.py` |
| Passenger roster | Confirmed tickets joined with customers, reservations and schedules for a line and travel date | `reports/views.py:roster()` |
| Administrator reports | Confirmed reservations, ticket fares, customers and lines for grouped sales/revenue totals | `reports/views.py:dashboard()` |

### Where the app writes to the database

| Action | What it writes |
|---|---|
| Register | Creates a user with the customer role |
| Book a trip | Creates a reservation and one or two tickets inside the booking transaction |
| Cancel a trip | Updates reservation status and cancellation time; retains the reservation and tickets as history |
| Post a question or reply | Creates a support question or representative reply; authorized Django admin moderation can delete questions/replies |
| Representative operations | Creates network assets; creates, edits or deletes eligible schedules and their stop snapshots |
| Administrator representative management | Creates or edits representative users; deletes an unreferenced account or deactivates one with protected history |
| Daily cron | Creates upcoming schedules and stop snapshots without duplicating existing services |

Report pages and CSV exports read data without changing reservations.

### Full CRUD on the core record

Representatives have create, read, update and delete operations for **train schedules** through the application pages. Editing and deletion are refused when any ticket history exists, including cancelled reservations. Administrators also manage representative accounts through application pages.

### Our transaction and what it protects

`bookings.services.create_reservation()` is wrapped in `transaction.atomic()`. It first locks the customer row to serialize repeated submissions, then locks the selected schedule rows with `select_for_update()` in primary-key order. While holding the locks, it validates the journey and any return leg, checks seats on every traveled segment, calculates the authoritative fare and discount, and creates the reservation and its tickets.

Both legs of a round trip are saved together. If a validation or database error escapes the transaction, its writes are rolled back, preventing a partial reservation. The schedule locks prevent two concurrent customers from both booking the last seat. A unique booking token prevents duplicate reservations when the same request is submitted twice; foreign keys, uniqueness rules and check constraints provide additional protection.

### Dashboard

The administrator dashboard groups confirmed sales through Django's `annotate()`, `Sum` and `Count`: monthly sales, reservations and revenue by line/customer, the highest-spending customer, and the top five lines by reservation count. Cancelled reservations are excluded from revenue. Monthly sales use booking creation dates; passenger rosters use travel dates.

### Input validation

`trains.forms.TrainForm` validates the train model before saving: a capacity of zero is rejected as a form error, and `train_positive_capacity` also prevents that value at the database level. `ScheduleForm.clean_departure()` rejects a departure in the past with "Schedule a departure in the future." Booking forms reject invalid passenger-category choices and require a return departure for round trips. Rules involving the current time or a complete journey are enforced by the application; database constraints cover structural rules such as valid keys, nonnegative fares and unique service/stop combinations.

### Security

- Django hashes account passwords and manages sessions.
- Privileged views enforce customer, representative or administrator roles on the server; public pages remain available without signing in.
- Cancellation checks both authentication and reservation ownership.
- The server recalculates fares and ignores browser-supplied price values.
- State-changing forms require POST and CSRF protection.
- The cron endpoint requires `CRON_SECRET`.
- Local secrets are in ignored `.env.local` files; Vercel supplies production environment variables. Production runs with `DEBUG` disabled.

## Business rules

| Rule | How it works |
|---|---|
| Segment fare | `base fare / (total stops - 1) * stops traveled` |
| Discounts | Child 25%, senior 35%, disabled 50% |
| Round trip | The return uses the same line in the opposite direction and departs after outbound arrival |
| Schedule edits | No reservation history, including cancelled bookings |
| Cancellation | Only the owner, before the reservation's first departure |

## Fixes over the original

| Original app | This version |
|---|---|
| Trusted the browser's fare | Calculates the fare on the server |
| Did not enforce cancellation ownership | Requires login and the reservation's owner |
| Could leave partial bookings | Creates reservations and tickets atomically |
| Stored plaintext passwords | Uses Django password hashing |
| Stored employee Social Security numbers | Collects no SSNs; sample data is fictional |
| Generated schedules on database connection | Uses a protected daily cron job and idempotent rolling generation |

## Additional features

The extra-feature requirement for teams of four or five does not apply to our three-person team. Implemented enhancements include CSV exports for sales reports and passenger rosters, per-segment seat-capacity checks, duplicate-submission protection, and an unanswered-question filter.

## Tech stack

- **Backend:** Django with server-rendered templates
- **Database:** Neon PostgreSQL in production
- **Auth:** Django authentication, sessions, a custom user model and role checks
- **Hosting:** Vercel, running Django as a serverless function
- **Scheduled work:** Vercel Cron calls a protected generation endpoint daily
- **CI:** GitHub Actions with PostgreSQL 17 on Python 3.12 and 3.13

## Project structure

```text
config/      Settings, root URLs, WSGI entry point
accounts/    Users, authentication, roles and representative management
trains/      Stations, trains, lines, schedules, stops and fares
bookings/    Reservations, tickets and cancellation
support/     Customer questions and representative replies
reports/     Sales/revenue reports and passenger rosters
templates/   Shared and per-application HTML templates
static/      CSS, JavaScript and icons
scripts/     Local environment setup
docs/        Architecture, verification and contribution documentation
.github/     CI workflow
schema.sql   PostgreSQL schema snapshot
Railwise_ER_Diagram.pdf   Application ER diagram
vercel.json  Vercel deployment and daily cron configuration
Start-Railwise.ps1       Local Windows launcher
```

## Run it locally

Use Python 3.12 or 3.13. For PostgreSQL, use a local development database or a separate hosted development database; the production database is Neon PostgreSQL.

```bash
git clone https://github.com/sidanttiru/railway-booking-django.git
cd railway-booking-django

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/setup_local.py
# Edit .env.local and set DATABASE_URL for your development PostgreSQL database.
python manage.py migrate
python manage.py bootstrap_demo
python manage.py runserver
```

Open http://127.0.0.1:8000. The setup helper generates private Django/cron secrets and demo passwords in ignored `.env.local` and `LOCAL-ACCESS.txt` files. Local demo passwords differ from the hosted demo passwords. Existing environment files and existing account passwords are preserved.

On Windows, `python` may be replaced with `py -3.13`; `.\Start-Railwise.ps1` can also prepare and start the application. If `DATABASE_URL` is left empty, local development uses SQLite for a quick demonstration. PostgreSQL is required to exercise production row-locking behavior.

For your own Django admin-site account, run `python manage.py createsuperuser` with a username distinct from the demo accounts. Its URL is `/system-admin/`. Application roles and Django staff/model permissions are separate; the hosted `admin` demo account has support-question/reply viewing and deletion permissions.

### Environment variables

The application explicitly loads `.env.local`, not `.env`. As an alternative to the setup helper, copy `.env.example` to `.env.local` and fill in your development database URL, random Django and cron secrets, and three distinct `DEMO_*_PASSWORD` values before running `bootstrap_demo`. Never commit private values. Vercel supplies production values through project environment variables.

### Tests

```bash
python manage.py test --settings=config.test_settings
```

This uses an isolated SQLite test database and skips the PostgreSQL-only concurrency test. GitHub Actions (`.github/workflows/tests.yml`) runs the complete suite on a disposable PostgreSQL 17 service with Python 3.12 and 3.13. To run that configuration yourself, use `python manage.py test --settings=config.ci_settings` with a separate PostgreSQL test connection whose role can create and remove the temporary test database.

## Deploy to Vercel

1. Import the repository into Vercel.
2. Configure project environment variables, including `DATABASE_URL`, `DJANGO_SECRET_KEY` and `CRON_SECRET`. Use hosted PostgreSQL; Vercel cannot reach your laptop's database.
3. Run Django migrations against the intended database and seed demo data explicitly when needed. Requests and builds do not perform automatic migrations or reset passwords.
4. Deploy. `vercel.json` defines the daily schedule-generation cron endpoint.

The deployed job runs daily at 09:00 UTC and generates services for a rolling 15 calendar days, including today. Generation is idempotent and protected by the cron secret.

## How AI was used (Section 10)

OpenAI Codex was used to help create and refine the final ER diagram, connect the Django application with Neon PostgreSQL, Vercel and GitHub, and generate and debug server-side implementation code. Server-side assistance included booking transactions, server-calculated fares, role and ownership checks, and schedule-generation logic. AI-generated code and diagram output were checked against the Django models and migrations and validated through automated tests and checks of the hosted application.

## Submission files

- [ER diagram](Railwise_ER_Diagram.pdf)
- [PostgreSQL schema](schema.sql)
- [Team contribution summary](docs/team-contributions.md), one paragraph per member
- The `final` Git tag identifies the final demonstration commit. Presentation slides and private demo-login details are supplied separately on Canvas.

## Team

| Person | Area | Shared duty |
|---|---|---|
| Sidant | Accounts and support | Styling, navigation, testing and README |
| Irving | Schedules and operations | Sample data and daily schedule job |
| Akshay | Bookings and reports | Vercel deployment and database |
