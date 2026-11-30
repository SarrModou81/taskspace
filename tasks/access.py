"""Fonctions d'accès communes (cahier des charges, sections 5 et 7).

Chaque vue qui lit ou modifie une liste, une tâche ou un commentaire passe par
l'une de ces fonctions. Les droits sont donc vérifiés côté serveur, pas
seulement en masquant les boutons.

- Un utilisateur qui n'est pas membre reçoit une 404 : on ne révèle même pas
  que la liste existe.
- Un membre qui tente une action réservée au propriétaire reçoit une 403.
"""

from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from .models import Task, TaskList


def get_list_for_member(user, list_id):
    """Renvoie la liste si `user` en est membre, sinon lève Http404."""
    return get_object_or_404(
        TaskList.objects.select_related("owner"),
        pk=list_id,
        memberships__user=user,
    )


def get_list_for_owner(user, list_id):
    """Renvoie la liste si `user` en est le propriétaire.

    Non-membre : Http404. Membre mais pas propriétaire : PermissionDenied (403).
    """
    task_list = get_list_for_member(user, list_id)
    if not task_list.is_owner(user):
        raise PermissionDenied("Seul le propriétaire de la liste peut faire cette action.")
    return task_list


def get_task_for_member(user, list_id, task_id):
    """Renvoie la tâche si elle appartient bien à la liste de l'URL et que `user` en est membre."""
    task_list = get_list_for_member(user, list_id)
    task = get_object_or_404(
        Task.objects.select_related("assignee", "created_by"),
        pk=task_id,
        task_list=task_list,  # /lists/1/tasks/9/ échoue si la tâche 9 est dans une autre liste
    )
    task.task_list = task_list  # évite une requête supplémentaire
    return task
