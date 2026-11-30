"""Vues de l'application (étape 3 : affichage).

Toutes les vues exigent une connexion (LoginRequiredMiddleware). Chaque lecture
passe par les fonctions de `access.py`, qui vérifient l'appartenance à la liste.
Les formulaires et actions arrivent à l'étape 4.
"""

from django.db.models import Case, Count, F, IntegerField, Q, Value, When
from django.shortcuts import render

from .access import get_list_for_member, get_task_for_member
from .models import Membership, Task, TaskList


def _open_first(queryset):
    """Tâches non terminées d'abord, puis par échéance (les tâches sans échéance en dernier)."""
    return queryset.annotate(
        done_rank=Case(When(status=Task.Status.DONE, then=Value(1)), default=Value(0), output_field=IntegerField())
    ).order_by("done_rank", F("due_at").asc(nulls_last=True), "created_at", "id")


def dashboard(request):
    # Sous-requête plutôt qu'un filtre sur la jointure : sinon Count("memberships")
    # ne compterait que l'adhésion de l'utilisateur connecté.
    my_list_ids = Membership.objects.filter(user=request.user).values("task_list_id")
    task_lists = (
        TaskList.objects.filter(pk__in=my_list_ids)
        .select_related("owner")
        .annotate(
            task_total=Count("tasks", distinct=True),
            done_total=Count("tasks", filter=Q(tasks__status=Task.Status.DONE), distinct=True),
            member_total=Count("memberships", distinct=True),
        )
        .order_by("name", "id")
    )
    assigned_tasks = list(_open_first(
        Task.objects.filter(assignee=request.user, task_list_id__in=my_list_ids)
        .select_related("task_list", "assignee")
    ))
    return render(request, "tasks/dashboard.html", {
        "task_lists": task_lists,
        "assigned_page": assigned_tasks,
        "assigned_count": len(assigned_tasks),
    })


def list_detail(request, list_id):
    task_list = get_list_for_member(request.user, list_id)
    tasks = _open_first(task_list.tasks.select_related("assignee"))
    memberships = task_list.memberships.select_related("user").order_by("joined_at", "id")
    done, total = task_list.progress()
    return render(request, "tasks/list_detail.html", {
        "task_list": task_list,
        "tasks_page": tasks,
        "memberships": memberships,
        "done": done,
        "total": total,
        "percent": round(done * 100 / total) if total else 0,
        "is_owner": task_list.is_owner(request.user),
    })


def task_detail(request, list_id, task_id):
    task = get_task_for_member(request.user, list_id, task_id)
    return render(request, "tasks/task_detail.html", {"task": task, "task_list": task.task_list})
