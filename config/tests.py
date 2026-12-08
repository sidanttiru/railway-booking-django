from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class IntegratedNavigationTests(TestCase):
    def test_public_pages_render(self):
        for name in ('home', 'trains:search', 'accounts:login', 'accounts:register'):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'railwise')
        self.assertRedirects(self.client.get(reverse('support:list')), reverse('accounts:login') + '?next=' + reverse('support:list'))

    def test_unsafe_mutations_require_csrf(self):
        user = get_user_model().objects.create_user(username='csrf-user', email='csrf@example.test', password='test-password')
        strict_client = Client(enforce_csrf_checks=True)
        strict_client.force_login(user)
        self.assertEqual(strict_client.post(reverse('support:create'), {'title': 'Question', 'body': 'Body'}).status_code, 403)
        self.assertEqual(strict_client.post(reverse('accounts:logout')).status_code, 403)

    def test_role_specific_navigation(self):
        for role in ('customer', 'rep', 'admin'):
            user = get_user_model().objects.create_user(username=role, email=f'{role}@example.test', password='test-password', role=role)
            self.client.force_login(user)
            response = self.client.get(reverse('home'))
            self.assertEqual(response.status_code, 200)
            if role == 'customer':
                self.assertContains(response, reverse('bookings:list'))
                self.assertNotContains(response, reverse('accounts:reps'))
            elif role == 'rep':
                self.assertContains(response, reverse('trains:operations'))
                self.assertContains(response, reverse('reports:roster'))
            else:
                self.assertContains(response, reverse('accounts:reps'))
                self.assertContains(response, reverse('reports:dashboard'))

    def test_database_health(self):
        self.assertEqual(self.client.get(reverse('health')).json(), {'status': 'ok', 'database': 'connected'})
