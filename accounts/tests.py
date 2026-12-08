import io
import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from support.models import Question, Reply

User = get_user_model()


class AccountTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user("traveler", "traveler@example.test", "TravelReady!276")
        self.admin = User.objects.create_user("manager", "manager@example.test", "TravelReady!276", role=User.Role.ADMIN)
        self.rep = User.objects.create_user("agent", "agent@example.test", "TravelReady!276", role=User.Role.REP)

    def test_registration_hashes_password_and_ignores_privilege_fields(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "newtraveler", "email": "NEW@EXAMPLE.TEST", "first_name": "New", "last_name": "Traveler",
            "password1": "SecureJourney!691", "password2": "SecureJourney!691",
            "role": "admin", "is_staff": "true", "is_superuser": "true",
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="newtraveler")
        self.assertEqual(user.email, "new@example.test")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertNotEqual(user.password, "SecureJourney!691")
        self.assertTrue(user.check_password("SecureJourney!691"))

    def test_registration_rejects_case_insensitive_duplicate_email(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "other", "email": "TRAVELER@EXAMPLE.TEST",
            "password1": "SecureJourney!691", "password2": "SecureJourney!691",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="other").exists())

    def test_customer_and_rep_cannot_manage_representatives(self):
        for user in (self.customer, self.rep):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("accounts:reps")).status_code, 403)
            self.assertEqual(self.client.post(reverse("accounts:rep_delete", args=[self.rep.pk])).status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.rep.pk).exists())

    def test_admin_can_create_edit_and_delete_rep(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("accounts:rep_create"), {
            "username": "newagent", "email": "newagent@example.test", "first_name": "Avery",
            "last_name": "Rider", "password": "SecureJourney!691", "is_active": "on", "role": "admin",
        })
        self.assertEqual(response.status_code, 302)
        rep = User.objects.get(username="newagent")
        self.assertEqual(rep.role, User.Role.REP)
        self.assertTrue(rep.check_password("SecureJourney!691"))
        self.assertFalse(rep.is_staff)
        response = self.client.post(reverse("accounts:rep_edit", args=[rep.pk]), {
            "username": rep.username, "email": rep.email, "first_name": "Updated", "last_name": "Rider",
            "password": "", "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        rep.refresh_from_db()
        self.assertEqual(rep.first_name, "Updated")
        self.assertTrue(rep.check_password("SecureJourney!691"))
        self.assertEqual(self.client.get(reverse("accounts:rep_delete", args=[rep.pk])).status_code, 200)
        self.assertTrue(User.objects.filter(pk=rep.pk).exists())
        self.client.post(reverse("accounts:rep_delete", args=[rep.pk]))
        self.assertFalse(User.objects.filter(pk=rep.pk).exists())

    def test_rep_with_historical_reply_is_deactivated(self):
        question = Question.objects.create(author=self.customer, title="Travel help", body="When do I board?")
        reply = Reply.objects.create(question=question, author=self.rep, body="Board ten minutes early.")
        self.client.force_login(self.admin)
        self.client.post(reverse("accounts:rep_delete", args=[self.rep.pk]))
        self.rep.refresh_from_db()
        self.assertFalse(self.rep.is_active)
        self.assertTrue(Reply.objects.filter(pk=reply.pk).exists())

    def test_logout_requires_post(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertEqual(self.client.post(reverse("accounts:logout")).status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_superuser_has_admin_role(self):
        superuser = User.objects.create_superuser("root", "root@example.test", "SecureJourney!691")
        self.client.force_login(superuser)
        self.assertEqual(superuser.effective_role, User.Role.ADMIN)
        self.assertEqual(self.client.get(reverse("accounts:reps")).status_code, 200)


class DemoBootstrapTests(TestCase):
    passwords = {
        "DEMO_CUSTOMER_PASSWORD": "DemoCustomer!9284",
        "DEMO_REP_PASSWORD": "DemoRepresentative!8392",
        "DEMO_ADMIN_PASSWORD": "DemoAdministrator!4928",
    }

    @patch("accounts.management.commands.bootstrap_demo.call_command")
    def test_bootstrap_is_idempotent_and_preserves_passwords(self, downstream):
        output = io.StringIO()
        with patch.dict(os.environ, self.passwords):
            call_command("bootstrap_demo", stdout=output)
        customer = User.objects.get(username="customer")
        rep = User.objects.get(username="rep")
        admin = User.objects.get(username="admin")
        self.assertEqual((customer.role, rep.role, admin.role), ("customer", "rep", "admin"))
        self.assertEqual(customer.get_full_name(), "Rowan Ellis")
        self.assertEqual(rep.get_full_name(), "Morgan Lee")
        self.assertEqual(admin.get_full_name(), "Avery Chen")
        self.assertTrue(customer.check_password(self.passwords["DEMO_CUSTOMER_PASSWORD"]))
        self.assertTrue(rep.check_password(self.passwords["DEMO_REP_PASSWORD"]))
        self.assertTrue(admin.check_password(self.passwords["DEMO_ADMIN_PASSWORD"]))
        before = {u.username: u.password for u in User.objects.all()}
        with patch.dict(os.environ, {key: "" for key in self.passwords}):
            call_command("bootstrap_demo", stdout=output)
        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(Question.objects.count(), 2)
        self.assertEqual(Reply.objects.count(), 2)
        self.assertEqual({u.username: u.password for u in User.objects.all()}, before)
        for password in self.passwords.values():
            self.assertNotIn(password, output.getvalue())
        self.assertGreaterEqual(downstream.call_count, 2)

    @patch("accounts.management.commands.bootstrap_demo.call_command")
    def test_missing_password_stops_before_any_changes(self, downstream):
        configured = self.passwords | {"DEMO_ADMIN_PASSWORD": ""}
        with patch.dict(os.environ, configured):
            with self.assertRaisesMessage(CommandError, "DEMO_ADMIN_PASSWORD"):
                call_command("bootstrap_demo", stdout=io.StringIO())
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Question.objects.count(), 0)
        downstream.assert_not_called()

    @patch("accounts.management.commands.bootstrap_demo.call_command")
    def test_existing_role_collision_is_not_silently_escalated(self, downstream):
        existing = User.objects.create_user("admin", "existing@example.test", "TravelReady!276", role="customer")
        with patch.dict(os.environ, self.passwords):
            with self.assertRaisesMessage(CommandError, "different role"):
                call_command("bootstrap_demo", stdout=io.StringIO())
        existing.refresh_from_db()
        self.assertEqual(existing.role, "customer")
        self.assertEqual(User.objects.count(), 1)
        downstream.assert_not_called()
