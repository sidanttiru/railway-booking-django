# Railwise

An online railway booking system built with Django and PostgreSQL.

**Live app:** https://railway-booking-django.vercel.app

## What it does and who it's for

Railwise is for people who ride regional trains and for the staff who run them. It covers 17 stations on 3 lines.

- **Customers** search trains, check stops and fares, book one-way or round trips, and cancel trips that haven't left yet.
- **Customer representatives** answer customer questions and manage the timetable.
- **Administrators** manage the rep accounts and read sales and revenue reports.

We rebuilt Railwise from an older JSP, Java (JDBC) and MySQL transit app. We kept the schema, features and business rules, rewrote all the code in Django, and fixed six security and data problems in the original. The [fixes table](#fixes-over-the-original) lists them.

### Demo accounts

| Role | Username | Password |
|---|---|---|
| Customer | TODO | TODO |
| Customer rep | TODO | TODO |
| Administrator | TODO | TODO |

> **TODO:** Fill in the demo logins above (the handbook asks for them). Use demo-only passwords, never a real one.

## Features by role

| Role | Can do |
|---|---|
| Customer | Register, log in and log out. Search trains by origin, destination and date, and sort the results. View each schedule's stops and fares. Book one-way or round trips with passenger discounts. View current and past reservations, and cancel trips that haven't departed. Post questions to support, and search or browse past questions. |
| Customer representative | Reply to customer questions. Add, edit and delete train schedules. Add trains, stations and lines. View schedules by station. List the customers booked on a transit line for a given date. |
| Administrator | Add, edit and delete representative accounts. View monthly sales, reservations and revenue by line or by customer, the best customer, and the top 5 lines. |

## Behind the product

### Database design

- **ER diagram:** [`docs/TODO-er-diagram.pdf`](docs/)
- **Schema:** [`schema.sql`](schema.sql)

All data lives in one hosted PostgreSQL database on Neon. The main tables are users (with a `role` field), stations, trains, transit lines, schedules, stops, reservations, tickets, support questions and replies.

Constraints beyond primary and foreign keys:

> **TODO:** List at least 2 real constraints from `schema.sql`, for example a `CHECK` on fares or a `UNIQUE` on a stop's position within a line. The grader checks this against the schema.

### Where the app reads from the database

| Page | What it reads |
|---|---|
| Train search | Schedules joined with trains, lines and stops, filtered by origin, destination and date |
| Schedule detail | Every stop on the line, with the fare to each one |
| My reservations | The logged-in customer's reservations and tickets, joined with their schedules |
| Support | Questions and their rep replies, searchable |
| Rep: customers on a line | Reservations joined with users and schedules, for one line on one date |
| Admin reports | Sales and revenue totals (see Dashboard below) |

### Where the app writes to the database

| Action | What it writes |
|---|---|
| Register | A new user with the customer role |
| Book a trip | A reservation and its tickets (inside a transaction, below) |
| Cancel a trip | Deletes the reservation and its tickets |
| Post a question / reply | A support question or a rep reply |
| Rep: manage schedules | Creates, edits or deletes schedules, trains, stations and lines |
| Admin: manage reps | Creates, edits or deletes rep accounts |
| Daily cron job | New schedules for the next several days |

### Full CRUD on the core record

Reps get full create, read, update and delete on **train schedules** through our own pages, not the Django admin. To protect customers, a rep can edit or delete a schedule only if nobody has booked it yet.

### Transaction

Booking a trip runs inside `transaction.atomic()`. One booking makes several changes that belong together: it creates the reservation, creates a ticket for each leg (two for a round trip), and stores the fare the server calculated. If any step fails, Django rolls back all of them, so a failed booking never leaves a reservation without its tickets.

> **TODO:** Our demo script says row locking prevents overselling. If the booking code uses `select_for_update()`, name the file and function here. If it doesn't, delete that claim from the pitch.

### Dashboard

The admin reports page computes totals with `GROUP BY` (Django's `annotate()` with `Sum` and `Count`): monthly sales, reservations and revenue by transit line or by customer, the best customer by total spend, and the top 5 lines by reservations.

### Input validation

> **TODO:** Name one form that rejects bad input with a clear message instead of an error page, for example the search form refusing a date in the past or the booking form refusing an invalid passenger type. Say which constraint backs it up in the database.

### Security

- Passwords are hashed by Django and never stored as plain text.
- Each page checks the user's role with a decorator, so customers can't open rep or admin pages.
- Customers can cancel only their own reservations; the app checks ownership on the server.
- The server calculates every fare. The browser never sends a price.
- The cron endpoint requires a secret.
- Secrets live in `.env` locally and in Vercel's environment variables, never in the repository. `DEBUG` is off on the public site.

## Business rules

| Rule | How it works |
|---|---|
| Segment fare | `base fare ÷ (total stops − 1) × stops traveled` |
| Discounts | Child 25%, senior 35%, disabled 50% |
| Round trip | The return leg runs the opposite direction on the same line and departs after the outbound trip arrives |
| Schedule edits | Reps can change or delete a schedule only if nobody has booked it |
| Cancellation | Customers can cancel only trips that haven't departed |

## Fixes over the original

| Original app | This version |
|---|---|
| Trusted the fare the browser sent, so a user could change the price | Calculates every fare on the server |
| Let anyone open the cancel page without checking login or ownership | Requires login and checks that the user owns the reservation |
| Could leave half-written records if booking failed partway | Wraps each booking in `transaction.atomic()` |
| Stored passwords as plain text | Hashes passwords through Django |
| Stored employee Social Security numbers | Stores no real personal data |
| Generated schedules every time something connected to the database | Generates schedules several days ahead from a daily, cron-triggered endpoint that requires a secret |

## Additional features

We're a team of three, so the handbook only requires the minimum. We also built:

- User accounts with login, logout and registration
- Role-based access for three roles: customer, rep and admin
- Search and sorting on the train results page
- Full CRUD on a second record: admins create, view, edit and delete rep accounts
- A daily scheduled job on Vercel Cron that generates upcoming schedules

## Tech stack

- **Backend:** Django with server-rendered templates
- **Database:** PostgreSQL on Neon
- **Auth:** Django's built-in authentication with one custom user model, a `role` field (customer, rep or admin), and role-check decorators
- **Hosting:** Vercel, running Django as a serverless function
- **Scheduled jobs:** Vercel Cron calls a protected endpoint once a day
- **CI:** GitHub Actions (`.github/workflows/`)

## Project structure

```
config/      Settings, root URLs, WSGI entry point
accounts/    Custom user model, roles, login and registration, rep management
trains/      Stations, trains, transit lines, schedules, stops, fare calculation
bookings/    Reservations and tickets, one-way and round trip
support/     Customer questions and rep replies
reports/     Admin sales and revenue reports
templates/   Shared and per-app HTML templates
static/      CSS, JS and images
scripts/     Helper scripts for sample data and maintenance
docs/        Project documentation
.github/     CI workflows
vercel.json  Vercel build, routing and cron config
Start-Railwise.ps1   Starts the app locally on Windows
```

## Run it locally

You need Python 3 (the version is set in `pyproject.toml`) and a PostgreSQL database, local or hosted.

```bash
git clone https://github.com/sidanttiru/railway-booking-django.git
cd railway-booking-django

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # fill in the values
python manage.py migrate
python manage.py createsuperuser   # creates your first admin
python manage.py runserver
```

Open http://127.0.0.1:8000.

On Windows, you can start the app with `.\Start-Railwise.ps1`.

### Environment variables

`.env.example` lists every variable the app needs, including `DATABASE_URL` and the Django secret key. Copy it to `.env` and fill in your values. `.env` is in `.gitignore`.

### Tests

```bash
python manage.py test
```

## Deploy to Vercel

1. Import the repo into Vercel.
2. Add the environment variables in the Vercel project settings. Use a hosted Postgres database, since Vercel can't reach `localhost`.
3. Deploy. `vercel.json` handles the build, routing and daily cron job.
4. Run migrations against the production database.

The Vercel Hobby plan allows one cron run per day, so the job generates schedules several days ahead.

## How AI was used

> **TODO:** Replace this with what your team actually did. Be specific and honest; the Q&A tests whether you understand the code without AI. A starting point:

We used AI tools (Claude, TODO: others) for:

- **Code:** TODO, for example translating the old JSP/JDBC logic into Django views, or debugging the Vercel deployment.
- **Writing:** drafting and editing this README and our demo script.

We reviewed and tested everything AI produced, and every team member can explain how the booking transaction, role checks, fare calculation and reports work.

## Team

| Person | Area | Shared duty |
|---|---|---|
| Sidant | Accounts and support | Styling, navigation, testing, README |
| Irving | Schedules and operations | Sample data, daily schedule job |
| Akshay | Bookings and reports | Vercel deployment, database |
