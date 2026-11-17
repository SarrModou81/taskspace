from django.contrib import admin

from .models import Comment, Membership, Task, TaskList


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    autocomplete_fields = ["user"]
    readonly_fields = ["joined_at"]


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0
    fields = ["title", "status", "assignee", "due_at"]
    show_change_link = True


@admin.register(TaskList)
class TaskListAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "member_count", "task_count", "created_at"]
    search_fields = ["name", "description", "owner__username"]
    list_select_related = ["owner"]
    autocomplete_fields = ["owner"]
    inlines = [MembershipInline, TaskInline]

    @admin.display(description="membres")
    def member_count(self, obj):
        return obj.memberships.count()

    @admin.display(description="tâches")
    def task_count(self, obj):
        return obj.tasks.count()


class CommentInline(admin.StackedInline):
    model = Comment
    extra = 0
    readonly_fields = ["created_at"]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ["title", "task_list", "status", "assignee", "due_at", "completed_at"]
    list_filter = ["status", "task_list"]
    search_fields = ["title", "description"]
    list_select_related = ["task_list", "assignee"]
    autocomplete_fields = ["task_list", "assignee", "created_by"]
    readonly_fields = ["completed_at", "created_at", "updated_at"]
    inlines = [CommentInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["task", "author", "created_at"]
    search_fields = ["body", "author__username", "task__title"]
    list_select_related = ["task", "author"]
    autocomplete_fields = ["task", "author"]


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ["task_list", "user", "joined_at"]
    list_select_related = ["task_list", "user"]
    autocomplete_fields = ["task_list", "user"]
