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
            ("GET", self.url("task_create", lid)),
            ("GET", self.url("task_edit", lid, tid)),
            ("POST", self.url("task_status", lid, tid)),
        ]

    def owner_urls(self):
        lid = self.task_list.pk
        return [
            ("GET", self.url("list_edit", lid)),
            ("POST", self.url("list_edit", lid)),
        ]

    def request(self, method, url, data=None):
        return self.client.post(url, data or {}) if method == "POST" else self.client.get(url)

    def test_visitor_is_redirected_to_login_everywhere(self):
        for method, url in self.member_urls() + self.owner_urls() + [("GET", self.url("list_create"))]:
            with self.subTest(url=url, method=method):
                response = self.request(method, url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response["Location"].startswith(reverse("accounts:login")))

    def test_non_member_gets_404_and_sees_nothing(self):
        self.login(self.outsider)
        for method, url in self.member_urls() + self.owner_urls():
            with self.subTest(url=url, method=method):
                response = self.request(method, url, {"status": "done", "body": "x", "identifier": "fatou"})
                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, "Écrire les vues", status_code=404)
        # Rien n'a changé.
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.TODO)
        self.assertTrue(TaskList.objects.filter(pk=self.task_list.pk).exists())
        self.assertFalse(self.task_list.is_member(self.outsider))

    def test_member_cannot_do_owner_actions(self):
        self.login(self.member)
        for method, url in self.owner_urls():
            with self.subTest(url=url, method=method):
                response = self.request(method, url, {"identifier": "fatou", "name": "Piratée"})
                self.assertEqual(response.status_code, 403)
        self.assertTrue(TaskList.objects.filter(pk=self.task_list.pk, name="Projet").exists())
        self.assertFalse(self.task_list.is_member(self.outsider))
        self.assertTrue(self.task_list.is_member(self.member))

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

    def test_owner_controls_hidden_from_members(self):
        self.login(self.member)
        response = self.client.get(self.url("list_detail", self.task_list.pk))
        self.assertNotContains(response, "Modifier la liste")
        self.login(self.owner)
        response = self.client.get(self.url("list_detail", self.task_list.pk))
        self.assertContains(response, "Modifier la liste")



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


# --- Étape 4 : listes, tâches, attribution, statuts --------------------------------------

class ListFormTests(ViewTestBase):
    def test_create_list_makes_user_owner_and_member(self):
        self.login(self.outsider)
        response = self.client.post(self.url("list_create"), {"name": "  Exposé  ", "description": ""})
        task_list = TaskList.objects.get(name="Exposé")
        self.assertRedirects(response, self.url("list_detail", task_list.pk))
        self.assertEqual(task_list.owner, self.outsider)
        self.assertTrue(task_list.is_member(self.outsider))
        self.assertContains(self.client.get(self.url("dashboard")), "Exposé")

    def test_list_name_is_required(self):
        self.login(self.owner)
        response = self.client.post(self.url("list_create"), {"name": "   "})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "errorlist")
        self.assertFalse(TaskList.objects.filter(name="").exists())

    def test_owner_can_rename(self):
        self.login(self.owner)
        response = self.client.post(self.url("list_edit", self.task_list.pk), {"name": "Projet final", "description": "x"})
        self.assertRedirects(response, self.url("list_detail", self.task_list.pk))
        self.task_list.refresh_from_db()
        self.assertEqual(self.task_list.name, "Projet final")


class TaskFormTests(ViewTestBase):
    def post_task(self, **data):
        payload = {"title": "Nouvelle", "description": "", "status": "todo", "assignee": "", "due_at": ""}
        payload.update(data)
        return self.client.post(self.url("task_create", self.task_list.pk), payload)

    def test_member_can_create_task(self):
        self.login(self.member)
        response = self.post_task(title="Rédiger le README", assignee=self.owner.pk, due_at="2026-12-09T18:00")
        self.assertRedirects(response, self.url("list_detail", self.task_list.pk))
        task = Task.objects.get(title="Rédiger le README")
        self.assertEqual(task.created_by, self.member)
        self.assertEqual(task.assignee, self.owner)
        self.assertEqual(task.status, Task.Status.TODO)
        # L'échéance saisie est interprétée dans le fuseau du projet et stockée en UTC.
        self.assertEqual(timezone.localtime(task.due_at).strftime("%Y-%m-%d %H:%M"), "2026-12-09 18:00")

    def test_task_without_assignee_or_due_date(self):
        self.login(self.member)
        self.post_task()
        task = Task.objects.get(title="Nouvelle")
        self.assertIsNone(task.assignee)
        self.assertIsNone(task.due_at)

    def test_title_is_required(self):
        self.login(self.member)
        response = self.post_task(title="   ")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "errorlist")
        self.assertFalse(Task.objects.filter(title="").exists())

    def test_invalid_status_is_rejected(self):
        self.login(self.member)
        response = self.post_task(status="bloquée")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.filter(title="Nouvelle").exists())

    def test_server_rejects_assignee_outside_the_list(self):
        self.login(self.owner)
        response = self.post_task(assignee=self.outsider.pk)
        self.assertEqual(response.status_code, 200)
        self.assertIn("assignee", response.context["form"].errors)
        self.assertFalse(Task.objects.filter(title="Nouvelle").exists())

    def test_assignee_choices_are_list_members(self):
        self.login(self.owner)
        form = self.client.get(self.url("task_create", self.task_list.pk)).context["form"]
        self.assertQuerySetEqual(form.fields["assignee"].queryset, [self.owner, self.member])

    def test_assigned_task_appears_on_assignee_dashboard(self):
        self.login(self.owner)
        self.post_task(title="Pour moussa", assignee=self.member.pk)
        self.login(self.member)
        self.assertContains(self.client.get(self.url("dashboard")), "Pour moussa")

    def test_member_can_edit_task(self):
        self.login(self.member)
        response = self.client.post(self.url("task_edit", self.task_list.pk, self.task.pk), {
            "title": "Écrire toutes les vues", "description": "Avec les tests", "status": "in_progress",
            "assignee": self.owner.pk, "due_at": "",
        })
        self.assertRedirects(response, self.url("task_detail", self.task_list.pk, self.task.pk))
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Écrire toutes les vues")
        self.assertEqual(self.task.status, Task.Status.IN_PROGRESS)
        self.assertEqual(self.task.assignee, self.owner)

    def test_edit_form_shows_due_date_in_local_time(self):
        due = timezone.make_aware(timezone.datetime(2026, 12, 2, 23, 30))
        self.task.due_at = due
        self.task.save()
        self.login(self.owner)
        response = self.client.get(self.url("task_edit", self.task_list.pk, self.task.pk))
        self.assertContains(response, 'value="2026-12-02T23:30"')


class TaskStatusTests(ViewTestBase):
    def set_status(self, status, **extra):
        return self.client.post(self.url("task_status", self.task_list.pk, self.task.pk), {"status": status, **extra})

    def test_mark_done_updates_completed_at_and_progress(self):
        self.login(self.member)
        response = self.set_status("done")
        self.assertRedirects(response, self.url("task_detail", self.task_list.pk, self.task.pk))
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.DONE)
        self.assertIsNotNone(self.task.completed_at)
        response = self.client.get(self.url("list_detail", self.task_list.pk))
        self.assertContains(response, "Avancement : 1 sur 1")

    def test_reopen_clears_completed_at(self):
        self.login(self.member)
        self.set_status("done")
        self.set_status("todo")
        self.task.refresh_from_db()
        self.assertIsNone(self.task.completed_at)

    def test_invalid_status_changes_nothing(self):
        self.login(self.member)
        self.set_status("supprimée")
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.TODO)

    def test_status_change_requires_post(self):
        self.login(self.member)
        response = self.client.get(self.url("task_status", self.task_list.pk, self.task.pk))
        self.assertEqual(response.status_code, 405)

    def test_redirects_to_safe_next_only(self):
        self.login(self.member)
        list_url = self.url("list_detail", self.task_list.pk)
        self.assertRedirects(self.set_status("done", next=list_url), list_url)
        response = self.set_status("todo", next="https://exemple-malveillant.com/")
        self.assertRedirects(response, self.url("task_detail", self.task_list.pk, self.task.pk))
