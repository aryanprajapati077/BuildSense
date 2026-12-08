from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("notifications", views.NotificationViewSet, basename="notifications")
router.register("threads", views.ThreadViewSet, basename="threads")
router.register("admin/activity", views.ActivityLogViewSet, basename="activity")

urlpatterns = router.urls
