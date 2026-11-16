"""Vues provisoires de l'étape 1.

Elles affichent les gabarits fournis, uniquement pour un utilisateur connecté
(LoginRequiredMiddleware). Les données réelles et le contrôle d'appartenance
à la liste arrivent à l'étape 3.
"""

from django.shortcuts import render


def dashboard(request):
    return render(request, "tasks/dashboard.html")


def list_detail(request, list_id):
    return render(request, "tasks/list_detail.html", {"list_id": list_id})


def task_detail(request, list_id, task_id):
    return render(request, "tasks/task_detail.html", {"list_id": list_id, "task_id": task_id})
