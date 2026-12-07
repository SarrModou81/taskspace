from django.urls import path

from . import views

app_name = "tasks"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    # Listes
    path("lists/new/", views.list_create, name="list_create"),
    path("lists/<int:list_id>/", views.list_detail, name="list_detail"),
    path("lists/<int:list_id>/edit/", views.list_edit, name="list_edit"),
    path("lists/<int:list_id>/delete/", views.list_delete, name="list_delete"),
    # Membres
    path("lists/<int:list_id>/members/add/", views.member_add, name="member_add"),
    path("lists/<int:list_id>/members/<int:user_id>/remove/", views.member_remove, name="member_remove"),
    # Tâches
    path("lists/<int:list_id>/tasks/new/", views.task_create, name="task_create"),
    path("lists/<int:list_id>/tasks/<int:task_id>/", views.task_detail, name="task_detail"),
    path("lists/<int:list_id>/tasks/<int:task_id>/edit/", views.task_edit, name="task_edit"),
    path("lists/<int:list_id>/tasks/<int:task_id>/status/", views.task_status, name="task_status"),
    # Commentaires
    path("lists/<int:list_id>/tasks/<int:task_id>/comments/", views.comment_create, name="comment_create"),
]
