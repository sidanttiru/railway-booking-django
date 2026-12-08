# Railwise

An online railway booking system built with Django.

Customers search train schedules, check stops and fares, and book or cancel one-way and round-trip reservations. Customer representatives manage schedules and answer customer questions. Administrators manage representative accounts and pull sales and revenue reports.

**Live demo:** https://railway-booking-django.vercel.app

Our team rebuilt this from an older JSP, Java (JDBC) and MySQL transit app. We kept the schema, features and business rules, rewrote the code, and fixed six security and data problems in the original. The [fixes table](#fixes-over-the-original) lists them.

## Features by role

| Role | Can do |
|---|---|
| Customer | Register, log in and log out. Search trains by origin, destination and date, and sort the results. View each schedule's stops and fares. Book one-way or round trips with passenger discounts. View current and past reservations, and cancel trips that haven't departed. Post questions to support, and search or browse past questions. |
| Customer representative | Reply to customer questions. Add, edit and delete train schedules. Add trains, stations and lines. View schedules by station. List the customers booked on a transit line for a given date. |
| Administrator | Add, edit and delete representative accounts. View monthly sales, reservations and revenue by line or by customer, the best customer, and the top 5 lines. |

## Tech stack

- **Backend:** Django with server-rendered templates
- **Database:** hosted PostgreSQL (Neon through Vercel)
- **Auth:** Django's built-in authentication with one custom user model, a `role` field (customer, rep or admin), and role-check decorators
- **Hosting:** Vercel, running Django as a serverless function
- **Scheduled jobs:** Vercel Cron calls a protected endpoint once a day to generate upcoming schedules
- **CI:** GitHub Actions (`.github/workflows/`)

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

You need Python 3.11+ and a PostgreSQL database, local or hosted.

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

On Windows, `.\Start-Railwise.ps1` sets up and starts the app in one step.

### Environment variables

`.env.example` lists every variable. The main ones:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django secret key |
| `DEBUG` | `True` locally, `False` in production |
| `DATABASE_URL` | Postgres connection string |
| `ALLOWED_HOSTS` | Hostnames the app serves |
| `CRON_SECRET` | Secret the schedule-generation endpoint checks before it runs |

Keep `.env` out of git.

### Sample data

Load sample stations, lines and schedules so search returns results:

```bash
# TODO: replace with the real command, e.g. python manage.py seed_data
```

## Tests

```bash
python manage.py test
```

GitHub Actions runs the same suite on every push.

## Deploy to Vercel

1. Import the repo into Vercel.
2. Add the environment variables in the Vercel project settings. Point `DATABASE_URL` at a hosted Postgres database, since Vercel can't reach `localhost`.
3. Deploy. `vercel.json` handles the build, routing and daily cron job.
4. Run migrations against the production database.

The Vercel Hobby plan allows one cron run per day, so the job generates schedules several days ahead.

## Team

| Person | Area | Shared duty |
|---|---|---|
| Sidant | Accounts and support | Styling, navigation, testing, README |
| Irving | Schedules and operations | Sample data, daily schedule job |
| Akshay | Bookings and reports | Vercel deployment, database |

We built Railwise as a course project, starting from the original Transit-App (JSP, Java, MySQL).
