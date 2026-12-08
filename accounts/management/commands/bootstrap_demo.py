"""Create the demonstration identities without publishing or resetting passwords."""
import os

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.core.management import call_command, get_commands
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from support.models import Question, Reply


class Command(BaseCommand):
    help = "Create demo users and help content, then seed railway/booking data. Requires DEMO_*_PASSWORD for new users."

    def handle(self, *args, **options):
        identities = [
            ("customer", User.Role.CUSTOMER, "Rowan", "Ellis", "DEMO_CUSTOMER_PASSWORD"),
            ("rep", User.Role.REP, "Morgan", "Lee", "DEMO_REP_PASSWORD"),
            ("admin", User.Role.ADMIN, "Avery", "Chen", "DEMO_ADMIN_PASSWORD"),
        ]
        # Check every new identity before any write, so missing credentials cannot
        # leave a half-initialized demonstration. Existing passwords are preserved.
        prepared = []
        for username, role, first_name, last_name, variable in identities:
            user = User.objects.filter(username=username).first()
            if user:
                if user.effective_role != role:
                    raise CommandError(f"Existing user '{username}' has a different role. Resolve it explicitly before demo setup.")
                prepared.append((user, None))
                continue
            password = os.environ.get(variable, "")
            if not password:
                raise CommandError(f"Set {variable} privately before creating demo user '{username}'. No changes were made.")
            email = f"{username}@example.test"
            if User.objects.filter(email__iexact=email).exists():
                raise CommandError(f"Demo email for '{username}' is already in use. No changes were made.")
            user = User(username=username, email=email, role=role, first_name=first_name, last_name=last_name)
            try:
                password_validation.validate_password(password, user)
            except ValidationError as exc:
                raise CommandError(f"The password configured in {variable} does not satisfy the password policy: {' '.join(exc.messages)}") from exc
            prepared.append((user, password))

        with transaction.atomic():
            users = {}
            for user, password in prepared:
                if password is not None:
                    user.set_password(password)
                    user.save()
                users[user.username] = user
            questions = [
                (
                    "Can I change or cancel my reservation?",
                    "I may need to change my travel plans. How do I cancel a reservation?",
                    "Open My bookings and choose the reservation. You can cancel before its first departure. To change a journey, cancel the eligible reservation and make a new booking.",
                ),
                (
                    "Which discounted fares are available?",
                    "Are there reduced fares for children, seniors, or disabled passengers?",
                    "Choose the passenger category when booking: children receive 25% off, seniors 35% off, and disabled passengers 50% off. Your final fare is shown before confirmation.",
                ),
            ]
            for title, body, answer in questions:
                question, _ = Question.objects.get_or_create(
                    author=users["customer"], title=title, defaults={"body": body},
                )
                Reply.objects.get_or_create(question=question, author=users["rep"], body=answer)

        # Railway generation uses its own short transactions. It is intentionally
        # outside the user seed transaction and never runs on application startup.
        call_command("seed_railway", verbosity=options["verbosity"])
        if "seed_bookings" in get_commands():
            call_command("seed_bookings", verbosity=options["verbosity"])
        self.stdout.write(self.style.SUCCESS("Demo users, support content, and sample data are ready. Existing passwords were preserved."))
