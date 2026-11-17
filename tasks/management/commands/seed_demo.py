"""Crée des données de démonstration : python manage.py seed_demo

Utilisateurs créés (mot de passe commun : Demo-Taskspace-2026) :
    awa, moussa, fatou

La commande peut être relancée : elle ne crée pas de doublons.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from tasks.models import Comment, Membership, Task, TaskList

PASSWORD = "Demo-Taskspace-2026"


class Command(BaseCommand):
    help = "Crée des utilisateurs, listes, tâches et commentaires de démonstration."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        users = {}
        for username in ["awa", "moussa", "fatou"]:
            user, created = User.objects.get_or_create(
                username=username, defaults={"email": f"{username}@example.com"}
            )
            if created:
                user.set_password(PASSWORD)
                user.save()
            users[username] = user

        now = timezone.now()

        projet, _ = TaskList.objects.get_or_create(
            name="Projet Django",
            owner=users["awa"],
            defaults={"description": "Réalisation de l'application de listes de tâches."},
        )
        Membership.objects.get_or_create(task_list=projet, user=users["moussa"])

        courses, _ = TaskList.objects.get_or_create(
            name="Préparation de l'exposé",
            owner=users["moussa"],
            defaults={"description": "Slides et répétition avant la soutenance."},
        )
        Membership.objects.get_or_create(task_list=courses, user=users["fatou"])

        TaskList.objects.get_or_create(name="Liste vide", owner=users["fatou"])

        tasks = [
            (projet, "Créer les modèles", Task.Status.DONE, "awa", -2),
            (projet, "Écrire les migrations", Task.Status.IN_PROGRESS, "moussa", 1),
            (projet, "Remplacer les blocs provisoires", Task.Status.TODO, "moussa", 7),
            (projet, "Relire le cahier des charges", Task.Status.TODO, None, None),
            (courses, "Faire le plan des slides", Task.Status.TODO, "fatou", 3),
        ]
        for task_list, title, status, assignee, due_in in tasks:
            Task.objects.get_or_create(
                task_list=task_list,
                title=title,
                defaults={
                    "status": status,
                    "assignee": users[assignee] if assignee else None,
                    "due_at": now + timedelta(days=due_in) if due_in is not None else None,
                    "created_by": task_list.owner,
                },
            )

        task = Task.objects.get(task_list=projet, title="Écrire les migrations")
        if not task.comments.exists():
            Comment.objects.create(task=task, author=users["awa"], body="Pense à tester la suppression des listes.")
            Comment.objects.create(task=task, author=users["moussa"], body="C'est noté, je m'en occupe demain.")

        self.stdout.write(self.style.SUCCESS(
            f"Données de démonstration prêtes. Comptes : awa, moussa, fatou (mot de passe : {PASSWORD})"
        ))
