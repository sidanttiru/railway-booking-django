# Architecture

The application rewrites the Transit-App business domain in Python and Django. The original repository's schema was inspected; its domain entities and behavior are preserved while customers and employees are consolidated into one custom user model. No legacy application code was copied. This project uses its own Django migrations and does not require an import of a legacy database.

## Runtime

```mermaid
flowchart LR
    Browser[Browser: HTML forms and Django sessions] --> Vercel[Vercel Django WSGI function]
    Vercel --> Templates[Server-rendered Django templates]
    Vercel --> DB[(Hosted PostgreSQL / Neon)]
    Browser --> CDN[Vercel CDN: collected static assets]
    Cron[Vercel Cron: daily at 09:00 UTC] -->|Bearer CRON_SECRET| Vercel
```

`config/wsgi.py` is the hosted entrypoint. `config/settings.py` loads private local environment values from `.env.local`; Vercel supplies deployed environment values. Production requires `DATABASE_URL` and `DJANGO_SECRET_KEY`. PostgreSQL connections use Psycopg, short connection lifetimes and disabled server-side cursors for compatibility with a pooled serverless database endpoint. SQLite is available for convenient local development and isolated tests.

The six Django modules are `accounts`, `trains`, `bookings`, `support`, `reports`, and `config`. Templates and static assets are shared across roles. The browser never supplies an authoritative fare or a privileged role.

## Data model

```mermaid
erDiagram
    User ||--o{ Reservation : owns
    User ||--o{ Question : asks
    User ||--o{ Reply : authors
    Question ||--o{ Reply : contains
    Reservation ||--|{ Ticket : contains
    Schedule ||--o{ Ticket : serves
    Line ||--o{ Schedule : operates
    Train ||--o{ Schedule : assigned
    Line ||--|{ LineStop : orders
    Station ||--o{ LineStop : appears
    Schedule ||--|{ ScheduleStop : snapshots
    Station ||--o{ ScheduleStop : calls
    Station ||--o{ Ticket : origin
    Station ||--o{ Ticket : destination
```

- `User` extends Django's `AbstractUser` with unique email and a `customer`, `rep`, or `admin` role. A superuser has the effective administrator role. Django hashes passwords; employee Social Security numbers are not stored.
- `LineStop` defines an ordered route and elapsed minutes from its first station. `ScheduleStop` snapshots an individual run's station order and times, including reversed runs. A route cannot be extended through the operations interface after schedules exist.
- `Reservation` belongs to one customer and records its trip type, passenger category, final fare, status and unique retry token. A one-way reservation has one `Ticket`; a round trip has two. Each ticket snapshots its stations, segment indices, departure, arrival and discounted fare.
- Cancellation retains the reservation and tickets. Protected foreign keys preserve historical customer, timetable and employee authorship records.

Database constraints enforce positive train capacity and line fares, unique line/departure/direction services, unique ordered stops, one ticket per reservation leg, valid ticket station order and nonnegative fares. Model validation and the application services enforce the remaining relationships.

## Submission artifacts

- [`schema.sql`](../schema.sql) contains the PostgreSQL table, key, constraint and index definitions for the application and Django's authentication, administration, session and migration tables. It contains no application records, account credentials or connection details.
- [`Railwise_ER_Diagram.pdf`](../Railwise_ER_Diagram.pdf) contains the supplied diagram of the 11 application entities and their 14 foreign-key relationships, with its surrounding header, legend and footer removed. Django's framework tables are omitted from the diagram.

The SQL is a schema-only snapshot for submission and inspection. It can recreate the structure in an empty PostgreSQL database/schema. For normal application installation, run `python manage.py migrate` rather than importing the snapshot: migration-history rows and seed data are not included in the SQL. Django models and migrations remain the source of truth.

## Roles and write boundaries

| Role | Main capabilities |
| --- | --- |
| Customer | Register and sign in; search/sort trains; book; inspect current/past tickets; cancel an owned trip before departure; ask and browse support questions. |
| Representative | Manage schedules without reservation history; add network assets and ordered line stops; inspect a station's timetable; reply to support questions; view passenger rosters by line and travel date. |
| Administrator | Manage representative accounts and inspect sales/revenue reports. |

`accounts.decorators.role_required(*roles)` checks active authentication and the effective role on the server. Read-only network browsing is public; support browsing requires a signed-in account. Privileged forms are protected by role checks and Django CSRF middleware. Mutations require POST; customer registration cannot select a privileged role. Representative deletion deactivates an account when historical protected records still refer to it.

## Shared service contracts

`trains.services.get_journey(schedule, origin, destination)` accepts a schedule and station objects or primary keys. It returns a dictionary containing `origin_stop`, `destination_stop`, `departure`, `arrival`, `fare`, `stops_traveled`, `duration` and supporting display values. It raises `ValidationError` when a station is missing, repeated or in the wrong travel order. It uses schedule stop snapshots and a server-side `Decimal` calculation:

```text
segment fare = line base fare / (schedule stop count - 1) * segments traveled
```

`bookings.services.create_reservation(...)` is the booking write path. It validates role, passenger category, route, departure deadline, return-leg direction and timing, capacity and the retry token. It calculates every leg's fare on the server and applies the child 25%, senior 35% or disabled 50% discount. Monetary amounts use cents and `ROUND_HALF_UP`.

`bookings.services.cancel_reservation(customer=..., reservation_id=...)` checks ownership and the first departure before changing the status. Cancellation releases capacity because availability counts only confirmed reservations.

`trains.services.generate_schedules(days=15, start_date=None)` generates all active valid routes in both directions for a rolling 15 calendar days, including today. This covers at least 14 days ahead. It returns the number of newly created services and is also exposed through the `generate_schedules` management command. `seed_railway` creates fictional sample assets and calls this service without changing existing users or routes.

## Transactions and concurrency

Booking runs in `transaction.atomic()`: failure on either round-trip leg rolls back the entire reservation. It first locks the customer to serialize retry tokens, then locks the selected schedule rows in primary-key order using PostgreSQL `SELECT FOR UPDATE OF` the schedule itself. It checks overlapping ticket segments under those locks, so competing bookings cannot both claim the last available seat. Joined line and train rows are not unnecessarily locked.

Schedule editing and deletion first lock the schedule row and check for **any** ticket history, including cancelled reservations. Editing recalculates all stop snapshots within the same transaction. A validation or database uniqueness failure rolls back the edit. Creation and route changes lock the line row; concurrent duplicate service keys are returned as form errors.

Daily generation locks and batches one line at a time. It reads existing service keys, inserts only missing schedules and bulk-inserts their stops in the same transaction. Repeated or overlapping authorized cron calls therefore remain idempotent. Generation does not modify existing schedules or run at application import, startup or database connection.

## Reports and scheduled work

Administrator reports aggregate confirmed reservations by **booking creation date**. Cancelled records are reported separately and excluded from revenue. Monthly and customer totals sum reservation fares; line totals sum ticket fares, with distinct reservation counts so a round trip is not counted twice. Best customer is ranked by revenue; the top five lines are ranked by reservation count, with deterministic tie breakers. Representative rosters use the ticket's **travel date** in Eastern time. Both report types support CSV export.

`vercel.json` configures a single daily cron call to `/trains/cron/generate/`. The endpoint requires a constant-time-checked `Authorization: Bearer <CRON_SECRET>` header and rejects requests when the secret is missing. No browser login is substituted for the cron secret.

Database migrations and initial seeding run as explicit setup commands against the intended database. Vercel deployment builds the Django function and collects static assets; application requests do not run migrations. The health endpoint checks database connectivity without exposing connection details. `Start-Railwise.ps1` prepares a local installation, while `.env.example` documents the environment keys. The verification record contains the observed test and deployment results.

The implementation was written from scratch in Python/Django. Feature and schema requirements reference the supplied outline and https://github.com/anthony-paulino/Transit-App; no Java/JSP source was copied.

## Verification

`config.test_settings` uses an isolated in-memory SQLite database; `config.ci_settings` exercises PostgreSQL in CI. Tests cover role boundaries, fare/discount calculations, return-leg rules, atomic rollback, cancellation ownership/deadlines, schedule reservation protection, cron authorization/idempotence, route search dates/order and report aggregation. PostgreSQL-only concurrency coverage is skipped under SQLite and must be run against PostgreSQL to substantiate row-lock behavior.
