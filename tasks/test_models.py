"""Tests des modèles de l'étape 2 (cahier des charges, section 4)."""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from .models import Comment, Membership, Task, TaskList

User = get_user_model()


def make_user(name):
    return User.objects.create_user(name, f"{name}@example.com", "Motdepasse-solide-2026")


class BaseModelTest(TestCase):
    def setUp(self):
        self.owner = make_user("awa")
        self.member = make_user("moussa")
        self.outsider = make_user("fatou")
        self.task_list = TaskList.objects.create(name="Projet", owner=self.owner)
        Membership.objects.create(task_list=self.task_list, user=self.member)

    def make_task(self, **kwargs):
        data = {"task_list": self.task_list, "title": "Tâche", "created_by": self.owner}
        data.update(kwargs)
        return Task.objects.create(**data)


class TaskListTests(BaseModelTest):
    def test_owner_is_automatically_a_member(self):
        new_list = TaskList.objects.create(name="Nouvelle", owner=self.outsider)
        self.assertTrue(new_list.is_member(self.outsider))
        self.assertTrue(new_list.is_owner(self.outsider))
        self.assertEqual(new_list.memberships.count(), 1)

    def test_saving_again_does_not_duplicate_owner_membership(self):
        self.task_list.description = "Mise à jour"
        self.task_list.save()
        self.assertEqual(self.task_list.memberships.filter(user=self.owner).count(), 1)

    def test_members_relation(self):
        self.assertQuerySetEqual(
            self.task_list.members.order_by("username"), [self.owner, self.member]
        )
        self.assertIn(self.task_list, self.member.task_lists.all())
        self.assertFalse(self.task_list.is_member(self.outsider))

    def test_name_is_required(self):
        with self.assertRaises(ValidationError):
            TaskList(name="   ", owner=self.owner).full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            TaskList.objects.create(name="", owner=self.owner)

    def test_timestamps_are_timezone_aware(self):
        self.assertTrue(timezone.is_aware(self.task_list.created_at))
        before = self.task_list.updated_at
        self.task_list.name = "Renommée"
        self.task_list.save()
        self.task_list.refresh_from_db()
        self.assertGreater(self.task_list.updated_at, before)

    def test_progress(self):
        self.assertEqual(self.task_list.progress(), (0, 0))  # « 0 sur 0 »
        self.make_task(status=Task.Status.DONE)
        self.make_task()
        self.make_task(status=Task.Status.IN_PROGRESS)
        self.assertEqual(self.task_list.progress(), (1, 3))


class MembershipTests(BaseModelTest):
    def test_same_user_cannot_be_added_twice(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.create(task_list=self.task_list, user=self.member)

    def test_joined_at_is_set(self):
        membership = Membership.objects.get(task_list=self.task_list, user=self.member)
        self.assertIsNotNone(membership.joined_at)


class TaskTests(BaseModelTest):
    def test_new_task_starts_as_todo(self):
        task = self.make_task()
        self.assertEqual(task.status, Task.Status.TODO)
        self.assertIsNone(task.completed_at)

    def test_status_limited_to_three_values(self):
        self.assertEqual(
            [value for value, _ in Task.Status.choices], ["todo", "in_progress", "done"]
        )
        with self.assertRaises(ValidationError):
            Task(task_list=self.task_list, title="X", created_by=self.owner, status="bloquée").full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_task(status="bloquée")

    def test_title_is_required(self):
        with self.assertRaises(ValidationError):
            Task(task_list=self.task_list, title="  ", created_by=self.owner).full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_task(title="")

    def test_completed_at_set_when_done_and_cleared_when_reopened(self):
        task = self.make_task()
        task.status = Task.Status.DONE
        task.save()
        self.assertIsNotNone(task.completed_at)
        first_completion = task.completed_at

        task.title = "Renommée"  # rester « Terminée » ne change pas la date
        task.save()
        self.assertEqual(task.completed_at, first_completion)

        task.status = Task.Status.TODO
        task.save()
        task.refresh_from_db()
        self.assertIsNone(task.completed_at)

    def test_completed_at_saved_with_update_fields(self):
        task = self.make_task()
        task.status = Task.Status.DONE
        task.save(update_fields=["status"])
        task.refresh_from_db()
        self.assertIsNotNone(task.completed_at)

    def test_optional_fields(self):
        task = self.make_task()
        task.full_clean()  # description, responsable et échéance vides sont acceptés
        self.assertIsNone(task.assignee)
        self.assertIsNone(task.due_at)

    def test_due_at_is_stored_as_aware_datetime(self):
        due = timezone.now() + timezone.timedelta(days=3)
        task = self.make_task(due_at=due)
        task.refresh_from_db()
        self.assertEqual(task.due_at, due)
        self.assertTrue(timezone.is_aware(task.due_at))

    def test_assignee_can_be_a_member(self):
        task = Task(task_list=self.task_list, title="X", created_by=self.owner, assignee=self.member)
        task.full_clean()

    def test_assignee_outside_the_list_is_rejected(self):
        task = Task(task_list=self.task_list, title="X", created_by=self.owner, assignee=self.outsider)
        with self.assertRaises(ValidationError) as ctx:
            task.full_clean()
        self.assertIn("assignee", ctx.exception.message_dict)


class CommentTests(BaseModelTest):
    def setUp(self):
        super().setUp()
        self.task = self.make_task()

    def test_member_can_comment(self):
        comment = Comment(task=self.task, author=self.member, body="Bien reçu")
        comment.full_clean()
        comment.save()
        self.assertEqual(self.task.comments.count(), 1)

    def test_body_cannot_be_empty(self):
        with self.assertRaises(ValidationError):
            Comment(task=self.task, author=self.member, body="   ").full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Comment.objects.create(task=self.task, author=self.member, body="")

    def test_author_must_be_member_when_posting(self):
        comment = Comment(task=self.task, author=self.outsider, body="Bonjour")
        with self.assertRaises(ValidationError) as ctx:
            comment.full_clean()
        self.assertIn("author", ctx.exception.message_dict)

    def test_comments_are_chronological(self):
        first = Comment.objects.create(task=self.task, author=self.owner, body="1")
        second = Comment.objects.create(task=self.task, author=self.member, body="2")
        self.assertEqual(list(self.task.comments.all()), [first, second])


class DeletionBehaviourTests(BaseModelTest):
    """Comportement à la suppression de chaque clé étrangère (section 4)."""

    def setUp(self):
        super().setUp()
        self.task = self.make_task(assignee=self.member)
        self.comment = Comment.objects.create(task=self.task, author=self.member, body="Note")
        # Une autre liste qui ne doit pas être touchée.
        self.other_list = TaskList.objects.create(name="Autre", owner=self.owner)
        self.other_task = Task.objects.create(task_list=self.other_list, title="Autre tâche", created_by=self.owner)
        self.other_comment = Comment.objects.create(task=self.other_task, author=self.owner, body="Autre")

    def test_deleting_a_list_deletes_only_its_tasks_comments_and_memberships(self):
        list_id = self.task_list.pk
        self.task_list.delete()
        self.assertFalse(Task.objects.filter(task_list_id=list_id).exists())
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())
        self.assertFalse(Membership.objects.filter(task_list_id=list_id).exists())
        # L'autre liste est intacte, et les utilisateurs aussi.
        self.assertTrue(Task.objects.filter(pk=self.other_task.pk).exists())
        self.assertTrue(Comment.objects.filter(pk=self.other_comment.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.member.pk).exists())

    def test_deleting_a_task_deletes_its_comments(self):
        self.task.delete()
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())
        self.assertTrue(Comment.objects.filter(pk=self.other_comment.pk).exists())

    def test_deleting_assignee_unassigns_task(self):
        self.comment.delete()  # sinon l'auteur protégé empêche la suppression
        self.member.delete()
        self.task.refresh_from_db()
        self.assertIsNone(self.task.assignee)

    def test_deleting_a_user_removes_their_memberships(self):
        user = make_user("ibou")
        Membership.objects.create(task_list=self.task_list, user=user)
        user.delete()
        self.assertFalse(Membership.objects.filter(user_id=user.pk).exists())

    def test_list_owner_cannot_be_deleted(self):
        with self.assertRaises(ProtectedError), transaction.atomic():
            self.owner.delete()

    def test_comment_author_cannot_be_deleted(self):
        with self.assertRaises(ProtectedError), transaction.atomic():
            self.member.delete()
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_task_creator_cannot_be_deleted(self):
        creator = make_user("ibou")
        Membership.objects.create(task_list=self.task_list, user=creator)
        self.make_task(created_by=creator)
        with self.assertRaises(ProtectedError), transaction.atomic():
            creator.delete()
