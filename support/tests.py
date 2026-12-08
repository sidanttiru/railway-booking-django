from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Question, Reply

User = get_user_model()


class SupportTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user("rider", "rider@example.test", "TravelReady!276")
        self.other = User.objects.create_user("other", "other@example.test", "TravelReady!276")
        self.rep = User.objects.create_user("support", "support@example.test", "TravelReady!276", role=User.Role.REP)
        self.question = Question.objects.create(author=self.customer, title="Luggage allowance", body="Can I bring a bicycle?")

    def test_questions_require_login(self):
        for url in (reverse("support:list"), reverse("support:detail", args=[self.question.pk]), reverse("support:create")):
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_customer_can_post_browse_and_search(self):
        self.client.force_login(self.customer)
        response = self.client.post(reverse("support:create"), {"title": "Refund process", "body": "How can I cancel?", "author": self.other.pk})
        self.assertEqual(response.status_code, 302)
        posted = Question.objects.get(title="Refund process")
        self.assertEqual(posted.author, self.customer)
        self.assertContains(self.client.get(reverse("support:list"), {"q": "bicycle"}), self.question.title)
        self.assertNotContains(self.client.get(reverse("support:list"), {"q": "bicycle"}), posted.title)
        self.assertContains(self.client.get(reverse("support:detail", args=[self.question.pk])), "Can I bring a bicycle?")

    def test_only_representatives_can_reply(self):
        self.client.force_login(self.customer)
        response = self.client.post(reverse("support:reply", args=[self.question.pk]), {"body": "Unauthorized answer"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Reply.objects.exists())
        self.client.force_login(self.rep)
        self.assertEqual(self.client.get(reverse("support:reply", args=[self.question.pk])).status_code, 405)
        response = self.client.post(reverse("support:reply", args=[self.question.pk]), {"body": "Bicycles are welcome off peak.", "author": self.other.pk})
        self.assertEqual(response.status_code, 302)
        reply = Reply.objects.get()
        self.assertEqual(reply.author, self.rep)
        self.assertEqual(reply.question, self.question)
        self.assertContains(self.client.get(reverse("support:list"), {"q": "off peak"}), self.question.title)
        self.assertNotContains(self.client.get(reverse("support:list"), {"status": "unanswered"}), self.question.title)

    def test_rep_cannot_create_customer_question(self):
        self.client.force_login(self.rep)
        self.assertEqual(self.client.post(reverse("support:create"), {"title": "Not customer", "body": "test"}).status_code, 403)

    def test_reply_content_is_escaped(self):
        Reply.objects.create(question=self.question, author=self.rep, body="<script>alert('x')</script>")
        self.client.force_login(self.customer)
        response = self.client.get(reverse("support:detail", args=[self.question.pk]))
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert")

    def test_post_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        response = client.post(reverse("support:create"), {"title": "No token", "body": "test"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Question.objects.filter(title="No token").exists())
