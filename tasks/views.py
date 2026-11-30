"""Vues de l'application.

Toutes les vues exigent une connexion (LoginRequiredMiddleware). Chaque lecture
et chaque écriture passe par les fonctions de `access.py`, qui vérifient
l'appartenance à la liste ou les droits du propriétaire.
Les changements d'état n'acceptent que POST (protection CSRF de Django).
"""

from django.contrib import messages
from django.db.models import Case, Count, F, IntegerField, Q, Value, When
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from .access import get_list_for_member, get_list_for_owner, get_task_for_member
from .forms import TaskForm, TaskListForm, TaskStatusForm
from .models import Membership, Task, TaskList



def _open_first(queryset):
    """Tâches non terminées d'abord, puis par échéance (les tâches sans échéance en dernier)."""
    return queryset.annotate(
        done_rank=Case(When(status=Task.Status.DONE, then=Value(1)), default=Value(0), output_field=IntegerField())
    ).order_by("done_rank", F("due_at").asc(nulls_last=True), "created_at", "id")


# --- Vue d'ensemble ---------------------------------------------------------------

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
    assigned = _open_first(
        Task.objects.filter(assignee=request.user, task_list_id__in=my_list_ids)
        .select_related("task_list", "assignee")
    )
    assigned_tasks = list(assigned)
    return render(request, "tasks/dashboard.html", {
        "task_lists": task_lists,
        "assigned_page": assigned_tasks,
        "assigned_count": len(assigned_tasks),
    })


# --- Listes ------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
def list_create(request):
    form = TaskListForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        task_list = form.save(commit=False)
        task_list.owner = request.user
        task_list.save()  # le propriétaire devient membre automatiquement
        messages.success(request, f"La liste « {task_list.name} » a été créée.")
        return redirect("tasks:list_detail", list_id=task_list.pk)
    return render(request, "tasks/list_form.html", {"form": form})


def _render_list_detail(request, task_list):
    tasks = _open_first(task_list.tasks.select_related("assignee"))
    memberships = task_list.memberships.select_related("user").order_by("joined_at", "id")
    done, total = task_list.progress()
    is_owner = task_list.is_owner(request.user)
    return render(request, "tasks/list_detail.html", {
        "task_list": task_list,
        "tasks_page": tasks,
        "memberships": memberships,
        "done": done,
        "total": total,
        "percent": round(done * 100 / total) if total else 0,
        "is_owner": is_owner,
    })


def list_detail(request, list_id):
    task_list = get_list_for_member(request.user, list_id)
    return _render_list_detail(request, task_list)


@require_http_methods(["GET", "POST"])
def list_edit(request, list_id):
    task_list = get_list_for_owner(request.user, list_id)
    form = TaskListForm(request.POST or None, instance=task_list)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "La liste a été mise à jour.")
        return redirect("tasks:list_detail", list_id=task_list.pk)
    return render(request, "tasks/list_form.html", {"form": form, "task_list": task_list})


# --- Tâches --------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
def task_create(request, list_id):
    task_list = get_list_for_member(request.user, list_id)
    form = TaskForm(request.POST or None, task_list=task_list)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        task.created_by = request.user
        task.save()
        messages.success(request, f"La tâche « {task.title} » a été ajoutée.")
        return redirect("tasks:list_detail", list_id=task_list.pk)
    return render(request, "tasks/task_form.html", {"form": form, "task_list": task_list})


def _render_task_detail(request, task):
    return render(request, "tasks/task_detail.html", {
        "task": task,
        "task_list": task.task_list,
        "statuses": Task.Status.choices,
    })


def task_detail(request, list_id, task_id):
    task = get_task_for_member(request.user, list_id, task_id)
    return _render_task_detail(request, task)


@require_http_methods(["GET", "POST"])
def task_edit(request, list_id, task_id):
    task = get_task_for_member(request.user, list_id, task_id)
    form = TaskForm(request.POST or None, instance=task, task_list=task.task_list)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "La tâche a été mise à jour.")
        return redirect("tasks:task_detail", list_id=list_id, task_id=task.pk)
    return render(request, "tasks/task_form.html", {"form": form, "task_list": task.task_list, "task": task})


@require_POST
def task_status(request, list_id, task_id):
    """Change le statut (ex. « Marquer comme terminée » / « Rouvrir »)."""
    task = get_task_for_member(request.user, list_id, task_id)
    form = TaskStatusForm(request.POST)
    if form.is_valid():
        task.status = form.cleaned_data["status"]
        task.save()  # completed_at est géré par Task.save()
        messages.success(request, f"« {task.title} » : {task.get_status_display()}.")
    else:
        messages.error(request, "Statut invalide.")
    next_url = request.POST.get("next")
    if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, request.is_secure()):
        return redirect(next_url)
    return redirect("tasks:task_detail", list_id=list_id, task_id=task.pk)
