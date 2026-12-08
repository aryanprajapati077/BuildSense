from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("properties", views.PropertyViewSet, basename="properties")
router.register("enquiries", views.EnquiryViewSet, basename="enquiries")
router.register("visits", views.SiteVisitViewSet, basename="visits")
router.register("offers", views.OfferViewSet, basename="offers")
router.register("referrals", views.ReferralViewSet, basename="referrals")
router.register("commissions", views.CommissionViewSet, basename="commissions")

urlpatterns = router.urls
