# Demonstration guide

Use https://railway-booking-django.vercel.app or run `Start-Railwise.ps1` from the project directory for a local installation. The generated accounts and private passwords are in the sibling `ACCESS.md` deliverable. Do not project or publish that file while presenting the application.

The application uses the `America/New_York` timezone for railway times. Select tomorrow, or another date within the rolling sample timetable, so booking and cancellation are available during the demonstration.

## Prepare the demonstration

1. Confirm `/health/` returns `status: ok` and `database: connected`.
2. Open the home page and inspect the available stations and lines. A fresh local installation can be initialized with `Start-Railwise.ps1`. For manual setup, configure the three private `DEMO_*_PASSWORD` values in `.env.local`, then run `manage.py migrate` and `manage.py bootstrap_demo`. The demo usernames are `customer`, `rep`, and `admin`; the hosted installation already has generated passwords in `ACCESS.md`.
3. Use separate browser sessions or sign out between the customer, representative, and administrator portions. The role shown in the navigation should match the account being demonstrated.
4. Keep one upcoming booking uncancelled for passenger and sales reporting, and use another reservation to demonstrate cancellation.

## Customer journey

1. Open **Create account** and register a new customer, or sign in with the supplied customer account. Registration always creates a customer role.
2. Search for a journey using an origin, a different destination served by the same line, and tomorrow's date. Select two stops from one of the sample lines shown on the home/search pages.
3. Change the sort option and inspect a service's ordered stops, departure/arrival times, and segment fare.
4. Start a one-way booking. Choose an adult, child, senior, or disabled fare category. Review the final price and confirm the reservation.
5. Open the reservation detail to show the ticket, route, travel time, and total fare. Show the current/upcoming and historical reservation sections.
6. Make a second reservation as a round trip. Choose a return on the same line in the opposite direction, departing after the outbound arrives. Review both tickets under the one reservation.
7. Cancel a reservation that has not departed. The status changes while the history remains available. The application will refuse cancellation after departure or by a different customer.
8. Open **Help & support**, search existing questions, and post a question such as “Can I bring a bicycle on this journey?” Do not include private information; support questions are shared with signed-in users.
9. Sign out using the navigation button.

There is no real payment step because the outline does not require a payment gateway. Ticket confirmation records the calculated fare without charging a card.

## Representative operations

1. Sign in with the supplied representative account.
2. Open operations and inspect the existing station, train, and line data. Add a sample station and train if desired.
3. Create a transit line with at least two ordered stops, a first-stop offset of zero, increasing later offsets, and a positive base fare.
4. Create a future schedule on a valid line and inspect its generated stop timetable. Edit or delete this schedule while it has no reservation history.
5. Attempt to edit a schedule used by a reservation. The application protects its booked history, including cancelled reservation history.
6. Open the station timetable and choose a station/date to list services passing through it.
7. Open the passenger/customer report, select the line/date of the uncancelled customer booking, and show the resulting customer list.
8. In **Help & support**, choose **Awaiting an answer**, open the customer's bicycle question, and post a reply. Search by a word in that reply to demonstrate reply-text search.
9. Sign out.

## Administrator reports and team management

1. Sign in with the supplied administrator account.
2. Open **Representatives** and add a representative with a unique username/email and a valid password. Edit their details or active status.
3. Delete the unused representative account. An account referenced by support replies is deactivated instead of erasing its history.
4. Open the reporting dashboard. Review monthly sales and reservation/revenue totals by transit line and customer.
5. Show the highest-spending customer and the top five lines. Lines rank by distinct confirmed reservation count, then revenue and name; the best customer ranks by revenue, then reservation count and username. Use the report filters where available.
6. Compare the retained cancelled booking with active sales: cancelled reservations remain visible in booking history and do not contribute to active revenue.
7. Sign out, then sign in as the customer to confirm the representative's support answer is visible.

## Demonstrate server-side safeguards

Use the automated regression tests as the repeatable evidence for malformed or adversarial requests:

```powershell
.venv\Scripts\python.exe manage.py test --settings=config.test_settings
```

The tests exercise role boundaries, posted privilege/author fields, fare tampering, reservation ownership, cancellation cutoffs, invalid returns, atomic booking, schedule protection, and cron authorization. Normal forms also use Django CSRF tokens. A request to `/trains/cron/generate/` without the configured bearer secret should be rejected; do not expose the secret during the demonstration.

## Refresh sample services

The deployment's daily Vercel Cron job runs at **09:00 UTC** and creates a rolling 14-day schedule horizon. Generation is idempotent. For a local demonstration, run `python manage.py generate_schedules` to ensure future schedules exist; there is no need to restart the app to trigger generation.

After presenting, remove any throwaway data that is no longer needed through the permitted application flows. Retain referenced bookings and support history so reports and past tickets remain consistent.
