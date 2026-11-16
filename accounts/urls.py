from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    # LoginView est déjà marquée « login_not_required » par Django.
    path("login/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    # LogoutView n'accepte que POST : pas de déconnexion par simple lien GET.
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", views.signup, name="signup"),
]
