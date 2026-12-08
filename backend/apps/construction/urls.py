from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("construction-requests", views.ConstructionRequestViewSet, basename="construction-requests")
router.register("designs", views.DesignViewSet, basename="designs")
router.register("quotations", views.QuotationViewSet, basename="quotations")
router.register("projects", views.ProjectViewSet, basename="projects")
router.register("expenses", views.ExpenseViewSet, basename="expenses")

urlpatterns = router.urls
