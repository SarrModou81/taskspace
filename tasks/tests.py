from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

PROTECTED_URLS = [
    ("tasks:dashboard", []),
    ("tasks:list_detail", [1]),
    ("tasks:task_detail", [1, 2]),
]


class AccessTests(TestCase):
    def test_named_urls(self):
        self.assertEqual(reverse("tasks:dashboard"), "/")
        self.assertEqual(reverse("tasks:list_detail", args=[3]), "/lists/3/")
        self.assertEqual(reverse("tasks:task_detail", args=[3, 7]), "/lists/3/tasks/7/")

    def test_visitor_is_redirected_to_login(self):
        login_url = reverse("accounts:login")
        for name, args in PROTECTED_URLS:
            with self.subTest(name=name):
                url = reverse(name, args=args)
                response = self.client.get(url)
                self.assertRedirects(response, f"{login_url}?next={url}")

    def test_connected_user_sees_pages(self):
        from .models import Task, TaskList

        user = User.objects.create_user("ibou", "ibou@example.com", "Motdepasse-solide-2026")
        task_list = TaskList.objects.create(name="Projet", owner=user)
        task = Task.objects.create(task_list=task_list, title="Tâche", created_by=user)
        self.client.force_login(user)
        pages = [
            ("tasks:dashboard", []),
            ("tasks:list_detail", [task_list.pk]),
            ("tasks:task_detail", [task_list.pk, task.pk]),
        ]
        for name, args in pages:
            with self.subTest(name=name):
                response = self.client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "css/style.css")


class SettingsTests(TestCase):
    def test_timezone_aware(self):
        self.assertTrue(settings.USE_TZ)
        self.assertTrue(settings.TIME_ZONE)

    def test_templates_and_static_configured(self):
        self.assertIn(settings.BASE_DIR / "templates", settings.TEMPLATES[0]["DIRS"])
        self.assertIn(settings.BASE_DIR / "static", settings.STATICFILES_DIRS)
