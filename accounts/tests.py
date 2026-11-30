from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

PASSWORD = "Motdepasse-solide-2026"


class SignUpTests(TestCase):
    url = reverse("accounts:signup")

    def post(self, **overrides):
        data = {
            "username": "awa",
            "email": "awa@example.com",
            "password1": PASSWORD,
            "password2": PASSWORD,
        }
        data.update(overrides)
        return self.client.post(self.url, data)

    def test_signup_page_is_public(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Créer un compte")

    def test_signup_creates_user_and_logs_in(self):
        response = self.post()
        self.assertRedirects(response, reverse("tasks:dashboard"))
        user = User.objects.get(username="awa")
        self.assertEqual(user.email, "awa@example.com")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)  # seule l'empreinte est stockée
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_email_is_required(self):
        response = self.post(email="")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())
        self.assertContains(response, "Ce champ est obligatoire")

    def test_duplicate_email_is_rejected_case_insensitive(self):
        User.objects.create_user("moussa", "awa@example.com", PASSWORD)
        response = self.post(email="AWA@Example.com")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Un compte utilise déjà cette adresse e-mail.")
        self.assertEqual(User.objects.count(), 1)

    def test_password_mismatch_shows_error(self):
        response = self.post(password2="autre-chose-2026")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())
        self.assertContains(response, 'class="errorlist"')

    def test_signup_requires_csrf_token(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post(self.url, {"username": "x"})
        self.assertEqual(response.status_code, 403)


class UserModelTests(TestCase):
    def test_email_is_normalised_and_unique_in_database(self):
        User.objects.create_user("a", "Ali@Example.COM", PASSWORD)
        self.assertEqual(User.objects.get().email, "ali@example.com")
        with self.assertRaises(IntegrityError):
            User.objects.create_user("b", "ali@example.com", PASSWORD)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("fatou", "fatou@example.com", PASSWORD)

    def test_login_page_is_public(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Connexion")

    def test_login_with_valid_credentials(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "fatou", "password": PASSWORD}
        )
        self.assertRedirects(response, reverse("tasks:dashboard"))

    def test_login_with_bad_password_shows_clear_error(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "fatou", "password": "mauvais"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "form-alert")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_redirects_to_next(self):
        from tasks.models import TaskList

        task_list = TaskList.objects.create(name="Projet", owner=self.user)
        target = reverse("tasks:list_detail", args=[task_list.pk])
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "fatou", "password": PASSWORD, "next": target},
        )
        self.assertRedirects(response, target)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_with_post(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_connected_user_sees_name_and_logout_button(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("tasks:dashboard"))
        self.assertContains(response, "fatou")
        self.assertContains(response, "Se déconnecter")
