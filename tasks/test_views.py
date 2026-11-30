"""Tests des vues (étapes 3 à 6) : accès, listes, membres, tâches, commentaires, suppression."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .models import Comment, Membership, Task, TaskList

User = get_user_model()
PASSWORD = "Motdepasse-solide-2026"


def make_user(name):
    return User.objects.create_user(name, f"{name}@example.com", PASSWORD)


class ViewTestBase(TestCase):
    def setUp(self):
        self.owner = make_user("awa")
        self.member = make_user("moussa")
        self.outsider = make_user("fatou")
        self.task_list = TaskList.objects.create(name="Projet", description="Le projet Django", owner=self.owner)
        Membership.objects.create(task_list=self.task_list, user=self.member)
        self.task = Task.objects.create(
            task_list=self.task_list, title="Écrire les vues", created_by=self.owner, assignee=self.member
        )
        self.comment = Comment.objects.create(task=self.task, author=self.member, body="Je m'en occupe")
        # Une autre liste, dont awa et moussa ne sont pas membres.
        self.other_list = TaskList.objects.create(name="Secret", owner=self.outsider)
        self.other_task = Task.objects.create(task_list=self.other_list, title="Tâche secrète", created_by=self.outsider)

    def login(self, user):
        self.client.force_login(user)

    def url(self, name, *args):
        return reverse(f"tasks:{name}", args=args)


# --- Étape 3 : accès et affichage ------------------------------------------------------

class AccessControlTests(ViewTestBase):
    def member_urls(self):
        lid, tid = self.task_list.pk, self.task.pk
        return [
            ("GET", self.url("list_detail", lid)),
            ("GET", self.url("task_detail", lid, tid)),
        ]

    def request(self, method, url, data=None):
        return self.client.post(url, data or {}) if method == "POST" else self.client.get(url)

    def test_visitor_is_redirected_to_login_everywhere(self):
        for method, url in self.member_urls():
            with self.subTest(url=url, method=method):
                response = self.request(method, url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response["Location"].startswith(reverse("accounts:login")))

    def test_non_member_gets_404_and_sees_nothing(self):
        self.login(self.outsider)
        for method, url in self.member_urls():
            with self.subTest(url=url, method=method):
                response = self.request(method, url, {"status": "done", "body": "x", "identifier": "fatou"})
                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, "Écrire les vues", status_code=404)
        # Rien n'a changé.
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.TODO)
        self.assertTrue(TaskList.objects.filter(pk=self.task_list.pk).exists())
        self.assertFalse(self.task_list.is_member(self.outsider))

    def test_task_must_belong_to_the_list_in_the_url(self):
        # awa est membre de « Projet » ; la tâche secrète est dans une autre liste.
        self.login(self.owner)
        response = self.client.get(self.url("task_detail", self.task_list.pk, self.other_task.pk))
        self.assertEqual(response.status_code, 404)

    def test_unknown_ids_give_404(self):
        self.login(self.owner)
        self.assertEqual(self.client.get(self.url("list_detail", 9999)).status_code, 404)
        self.assertEqual(self.client.get(self.url("task_detail", self.task_list.pk, 9999)).status_code, 404)


class DashboardTests(ViewTestBase):
    def test_shows_only_lists_of_the_member(self):
        self.login(self.member)
        response = self.client.get(self.url("dashboard"))
        self.assertContains(response, "Projet")
        self.assertNotContains(response, "Secret")
        self.assertEqual(list(response.context["task_lists"]), [self.task_list])

    def test_list_card_shows_members_and_progress(self):
        Task.objects.create(task_list=self.task_list, title="Finie", created_by=self.owner, status=Task.Status.DONE)
        self.login(self.owner)
        response = self.client.get(self.url("dashboard"))
        card = response.context["task_lists"][0]
        self.assertEqual((card.member_total, card.done_total, card.task_total), (2, 1, 2))
        self.assertContains(response, "1 sur 2 terminée")

    def test_shows_tasks_assigned_to_me_only(self):
        self.login(self.member)
        response = self.client.get(self.url("dashboard"))
        self.assertContains(response, "Écrire les vues")
        self.login(self.owner)
        response = self.client.get(self.url("dashboard"))
        self.assertEqual(response.context["assigned_count"], 0)

    def test_empty_states(self):
        newcomer = make_user("ibou")
        self.login(newcomer)
        response = self.client.get(self.url("dashboard"))
        self.assertContains(response, "Aucune liste pour l'instant")
        self.assertContains(response, "Aucune tâche ne vous est attribuée")

    def test_open_tasks_come_first(self):
        done = Task.objects.create(task_list=self.task_list, title="Déjà finie", created_by=self.owner,
                                   assignee=self.member, status=Task.Status.DONE)
        soon = Task.objects.create(task_list=self.task_list, title="Urgente", created_by=self.owner,
                                   assignee=self.member, due_at=timezone.now() + timedelta(days=1))
        self.login(self.member)
        page = self.client.get(self.url("dashboard")).context["assigned_page"]
        self.assertEqual(list(page), [soon, self.task, done])


class ListDetailTests(ViewTestBase):
    def test_shows_tasks_members_and_progress(self):
        self.login(self.member)
        response = self.client.get(self.url("list_detail", self.task_list.pk))
        self.assertContains(response, "Écrire les vues")
        self.assertContains(response, "awa")
        self.assertContains(response, "moussa")
        self.assertContains(response, "Avancement : 0 sur 1")
        self.assertNotContains(response, "Tâche secrète")

    def test_empty_list_shows_zero_on_zero(self):
        empty = TaskList.objects.create(name="Vide", owner=self.owner)
        self.login(self.owner)
        response = self.client.get(self.url("list_detail", empty.pk))
        self.assertContains(response, "Avancement : 0 sur 0")
        self.assertContains(response, "aucune tâche")

    def test_task_detail_shows_details(self):
        self.login(self.member)
        response = self.client.get(self.url("task_detail", self.task_list.pk, self.task.pk))
        for text in ["Écrire les vues", "À faire", "moussa", "Sans échéance", "Projet"]:
            self.assertContains(response, text)



class QueryCountTests(ViewTestBase):
    """Pas une requête par carte ou par ligne (section 7)."""

    def count_queries(self, url):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(ctx.captured_queries)

    def add_rows(self, n):
        for i in range(n):
            other = make_user(f"u{TaskList.objects.count()}_{i}")
            task_list = TaskList.objects.create(name=f"Liste {i}", owner=self.owner)
            Membership.objects.create(task_list=self.task_list, user=other)
            task = Task.objects.create(task_list=self.task_list, title=f"T{i}", created_by=self.owner, assignee=other)
            Task.objects.create(task_list=task_list, title=f"A{i}", created_by=self.owner, assignee=self.owner)
            Comment.objects.create(task=self.task, author=self.owner, body=f"c{i}")

    def test_query_count_does_not_grow_with_rows(self):
        # Une tâche attribuée dès le départ : avec zéro élément, Django ne charge pas la page.
        Task.objects.create(task_list=self.task_list, title="Pour awa", created_by=self.owner, assignee=self.owner)
        self.login(self.owner)
        urls = [
            self.url("dashboard"),
            self.url("list_detail", self.task_list.pk),
            self.url("task_detail", self.task_list.pk, self.task.pk),
        ]
        before = [self.count_queries(u) for u in urls]
        self.add_rows(6)
        after = [self.count_queries(u) for u in urls]
        self.assertEqual(before, after)

