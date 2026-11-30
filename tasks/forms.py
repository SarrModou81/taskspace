from django import forms
from django.contrib.auth import get_user_model

from .models import Task, TaskList

User = get_user_model()


class TaskListForm(forms.ModelForm):
    class Meta:
        model = TaskList
        fields = ["name", "description"]
        labels = {"name": "Nom de la liste", "description": "Description (facultative)"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Le nom de la liste est obligatoire.")
        return name


class DateTimeLocalInput(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%dT%H:%M", **kwargs)


class TaskForm(forms.ModelForm):
    """Formulaire de tâche. Le choix du responsable est limité aux membres de la liste."""

    due_at = forms.DateTimeField(
        label="Échéance (facultative)",
        required=False,
        widget=DateTimeLocalInput(),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"],
    )

    class Meta:
        model = Task
        fields = ["title", "description", "status", "assignee", "due_at"]
        labels = {
            "title": "Titre",
            "description": "Description (facultative)",
            "status": "Statut",
            "assignee": "Responsable (facultatif)",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, task_list, **kwargs):
        super().__init__(*args, **kwargs)
        self.task_list = task_list
        self.instance.task_list = task_list
        # Un ModelChoiceField refuse toute valeur hors de son queryset :
        # un identifiant d'utilisateur extérieur à la liste est rejeté par le serveur.
        self.fields["assignee"].queryset = User.objects.filter(
            memberships__task_list=task_list
        ).order_by("username")
        self.fields["assignee"].empty_label = "Non attribuée"
        self.fields["assignee"].label_from_instance = lambda user: user.get_username()

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("Le titre est obligatoire.")
        return title


class TaskStatusForm(forms.Form):
    status = forms.ChoiceField(choices=Task.Status.choices)
