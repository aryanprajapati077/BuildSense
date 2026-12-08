from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views
from .team import TeamViewSet

router = DefaultRouter()
router.register("directory", views.DirectoryViewSet, basename="directory")
router.register("admin/team", TeamViewSet, basename="admin-team")
router.register("admin/users", views.AdminUserViewSet, basename="admin-users")

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("auth/change-password/", views.ChangePasswordView.as_view(), name="change-password"),
    path("", include(router.urls)),
]
