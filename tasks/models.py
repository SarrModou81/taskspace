"""Modèle de données de l'application (cahier des charges, section 4).

Comportement à la suppression des clés étrangères :

| Clé étrangère          | on_delete | Conséquence                                                    |
|------------------------|-----------|----------------------------------------------------------------|
| TaskList.owner         | PROTECT   | Un utilisateur qui possède des listes ne peut pas être supprimé.|
| Membership.task_list   | CASCADE   | Supprimer une liste retire ses adhésions.                       |
| Membership.user        | CASCADE   | Supprimer un utilisateur retire ses adhésions.                  |
| Task.task_list         | CASCADE   | Supprimer une liste efface ses tâches.                          |
| Task.created_by        | PROTECT   | On garde l'historique : l'auteur d'une tâche ne peut pas être supprimé. |
| Task.assignee          | SET_NULL  | La tâche redevient non attribuée.                               |
| Comment.task           | CASCADE   | Supprimer une tâche (ou sa liste) efface ses commentaires.      |
| Comment.author         | PROTECT   | Les commentaires sont conservés : leur auteur ne peut pas être supprimé. |

Pour retirer un utilisateur qui a un historique, on le désactive (`is_active = False`)
au lieu de le supprimer, comme le recommande Django.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone


class TaskList(models.Model):
    name = models.CharField("nom", max_length=120)
    description = models.TextField("description", blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_task_lists",
        verbose_name="propriétaire",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="Membership",
        related_name="task_lists",
        verbose_name="membres",
    )
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "liste de tâches"
        verbose_name_plural = "listes de tâches"
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(condition=~Q(name=""), name="tasklist_name_not_empty"),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        # Une valeur vide est déjà refusée par Django (« Ce champ est obligatoire ») ;
        # on refuse en plus une valeur faite uniquement d'espaces.
        raw = self.name or ""
        self.name = raw.strip()
        if raw and not self.name:
            raise ValidationError({"name": "Le nom de la liste est obligatoire."})

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        with transaction.atomic():
            super().save(*args, **kwargs)
            if is_new:
                # Le propriétaire est également membre (section 4).
                Membership.objects.get_or_create(task_list=self, user=self.owner)

    def is_member(self, user):
        if not user or not user.is_authenticated:
            return False
        return self.memberships.filter(user=user).exists()

    def is_owner(self, user):
        return bool(user and user.is_authenticated and user.pk == self.owner_id)

    def progress(self):
        """Renvoie (tâches terminées, toutes les tâches). Une liste vide donne (0, 0)."""
        total = self.tasks.count()
        done = self.tasks.filter(status=Task.Status.DONE).count()
        return done, total


class Membership(models.Model):
    task_list = models.ForeignKey(
        TaskList, on_delete=models.CASCADE, related_name="memberships", verbose_name="liste"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="utilisateur",
    )
    joined_at = models.DateTimeField("ajouté le", auto_now_add=True)

    class Meta:
        verbose_name = "adhésion"
        verbose_name_plural = "adhésions"
        ordering = ["joined_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["task_list", "user"], name="unique_membership"),
        ]

    def __str__(self):
        return f"{self.user} dans « {self.task_list} »"


class Task(models.Model):
    class Status(models.TextChoices):
        TODO = "todo", "À faire"
        IN_PROGRESS = "in_progress", "En cours"
        DONE = "done", "Terminée"

    task_list = models.ForeignKey(
        TaskList, on_delete=models.CASCADE, related_name="tasks", verbose_name="liste"
    )
    title = models.CharField("titre", max_length=200)
    description = models.TextField("description", blank=True)
    status = models.CharField(
        "statut", max_length=20, choices=Status.choices, default=Status.TODO
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tasks",
        verbose_name="responsable",
    )
    due_at = models.DateTimeField("échéance", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_tasks",
        verbose_name="créée par",
    )
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)
    completed_at = models.DateTimeField("terminée le", null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "tâche"
        verbose_name_plural = "tâches"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=~Q(title=""), name="task_title_not_empty"),
            models.CheckConstraint(
                condition=Q(status__in=["todo", "in_progress", "done"]),
                name="task_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["task_list", "status"]),
            models.Index(fields=["assignee", "status"]),
        ]

    def __str__(self):
        return self.title

    @property
    def is_done(self):
        return self.status == self.Status.DONE

    @property
    def is_overdue(self):
        return bool(self.due_at and not self.is_done and self.due_at < timezone.now())

    def clean(self):
        raw = self.title or ""
        self.title = raw.strip()
        errors = {}
        if raw and not self.title:
            errors["title"] = "Le titre est obligatoire."
        # Le responsable doit être un membre actuel de la même liste (sections 2 et 6).
        if self.assignee_id and self.task_list_id:
            if not Membership.objects.filter(
                task_list_id=self.task_list_id, user_id=self.assignee_id
            ).exists():
                errors["assignee"] = "Le responsable doit être membre de cette liste."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        # completed_at est renseigné au passage à « Terminée » et effacé si la tâche est rouverte.
        if self.status == self.Status.DONE:
            if self.completed_at is None:
                self.completed_at = timezone.now()
        else:
            self.completed_at = None
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "status" in update_fields:
            kwargs["update_fields"] = {*update_fields, "completed_at"}
        super().save(*args, **kwargs)


class Comment(models.Model):
    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name="comments", verbose_name="tâche"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="comments",
        verbose_name="auteur",
    )
    body = models.TextField("commentaire")
    created_at = models.DateTimeField("publié le", auto_now_add=True)

    class Meta:
        verbose_name = "commentaire"
        verbose_name_plural = "commentaires"
        ordering = ["created_at", "id"]  # ordre chronologique
        constraints = [
            models.CheckConstraint(condition=~Q(body=""), name="comment_body_not_empty"),
        ]

    def __str__(self):
        return f"Commentaire de {self.author} sur « {self.task} »"

    def clean(self):
        raw = self.body or ""
        self.body = raw.strip()
        errors = {}
        if raw and not self.body:
            errors["body"] = "Le commentaire ne peut pas être vide."
        # L'auteur doit être membre de la liste au moment de la publication (section 4).
        if self.author_id and self.task_id and self._state.adding:
            if not Membership.objects.filter(
                task_list_id=self.task.task_list_id, user_id=self.author_id
            ).exists():
                errors["author"] = "Seuls les membres de la liste peuvent commenter."
        if errors:
            raise ValidationError(errors)
