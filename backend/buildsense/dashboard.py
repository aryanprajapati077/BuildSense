"""One endpoint that returns the headline numbers for the signed-in user's role."""

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.communication.models import ActivityLog
from apps.communication.serializers import ActivityLogSerializer
from apps.construction.models import ConstructionRequest, Design, Expense, Project, Quotation
from apps.payments.models import Payment
from apps.properties.models import Commission, Enquiry, Offer, Property, SavedProperty, SiteVisit
from buildsense.permissions import Role

User = get_user_model()


def stat(key, label, value, link="", money=False):
    return {"key": key, "label": label, "value": str(value or 0) if money else (value or 0), "link": link, "money": money}


def total(qs, field="amount"):
    return qs.aggregate(s=Sum(field))["s"] or 0


def upcoming_visits(q):
    return SiteVisit.objects.filter(q, status__in=["requested", "confirmed"], scheduled_at__gte=timezone.now()).count()


ACTIVE_PROJECTS = ["planning", "in_progress", "on_hold"]


def buyer_stats(u):
    return [
        stat("saved", "Saved properties", SavedProperty.objects.filter(user=u).count(), "/app/saved"),
        stat("enquiries", "Open enquiries", Enquiry.objects.filter(buyer=u).exclude(status="closed").count(), "/app/enquiries"),
        stat("visits", "Upcoming visits", upcoming_visits(Q(buyer=u)), "/app/visits"),
        stat("requests", "Construction requests", ConstructionRequest.objects.filter(buyer=u).exclude(status="cancelled").count(), "/app/requests"),
        stat("quotations", "Quotations to review", Quotation.objects.filter(request__buyer=u, status="submitted").count(), "/app/requests"),
        stat("projects", "Active projects", Project.objects.filter(buyer=u, status__in=ACTIVE_PROJECTS).count(), "/app/projects"),
        stat("due", "Payments due", total(Payment.objects.filter(payer=u, status="requested")), "/app/payments", money=True),
        stat("paid", "Total paid", total(Payment.objects.filter(payer=u, status="confirmed")), "/app/payments", money=True),
    ]


def seller_stats(u):
    props = Property.objects.filter(seller=u)
    return [
        stat("listings", "My listings", props.exclude(status="archived").count(), "/app/listings"),
        stat("live", "Live listings", props.filter(status="approved").count(), "/app/listings"),
        stat("pending", "Awaiting approval", props.filter(status="pending").count(), "/app/listings"),
        stat("enquiries", "New enquiries", Enquiry.objects.filter(property__seller=u, status="new").count(), "/app/enquiries"),
        stat("visits", "Upcoming visits", upcoming_visits(Q(property__seller=u)), "/app/visits"),
        stat("offers", "Pending offers", Offer.objects.filter(property__seller=u, status="pending").count(), "/app/offers"),
        stat("sold", "Properties sold", props.filter(status="sold").count(), "/app/listings"),
        stat("received", "Payments received", total(Payment.objects.filter(payee=u, status="confirmed")), "/app/payments", money=True),
    ]


def broker_stats(u):
    props = Property.objects.filter(broker=u)
    commissions = Commission.objects.filter(broker=u)
    return [
        stat("listings", "Managed listings", props.exclude(status="archived").count(), "/app/listings"),
        stat("enquiries", "New enquiries", Enquiry.objects.filter(assigned_to=u, status="new").count(), "/app/enquiries"),
        stat("visits", "Upcoming visits", upcoming_visits(Q(host=u)), "/app/visits"),
        stat("offers", "Pending offers", Offer.objects.filter(property__broker=u, status="pending").count(), "/app/offers"),
        stat("deals", "Deals closed", commissions.count(), "/app/commissions"),
        stat("earned", "Commission earned", total(commissions.filter(status="paid")), "/app/commissions", money=True),
        stat("pending_commission", "Commission pending", total(commissions.filter(status="pending")), "/app/commissions", money=True),
    ]


def construction_stats(u):
    projects = Project.objects.filter(company=u)
    return [
        stat("requests", "Open requests", ConstructionRequest.objects.filter(companies=u).exclude(status__in=["contracted", "cancelled"]).count(), "/app/requests"),
        stat("quotations", "Quotations awaiting reply", Quotation.objects.filter(company=u, status="submitted").count(), "/app/quotations"),
        stat("projects", "Active projects", projects.filter(status__in=ACTIVE_PROJECTS).count(), "/app/projects"),
        stat("completed", "Completed projects", projects.filter(status="completed").count(), "/app/projects"),
        stat("contract_value", "Contract value", total(projects.exclude(status="cancelled"), "budget"), "/app/projects", money=True),
        stat("expenses", "Total expenses", total(Expense.objects.filter(project__company=u)), "/app/expenses", money=True),
        stat("received", "Payments received", total(Payment.objects.filter(payee=u, status="confirmed")), "/app/payments", money=True),
        stat("outstanding", "Awaiting payment", total(Payment.objects.filter(payee=u, status__in=["requested", "paid"])), "/app/payments", money=True),
    ]


def architect_stats(u):
    reqs = ConstructionRequest.objects.filter(architect=u)
    return [
        stat("invitations", "New invitations", reqs.filter(architect_status="invited").count(), "/app/requests"),
        stat("active", "Active requests", reqs.filter(architect_status="accepted").exclude(status__in=["contracted", "cancelled"]).count(), "/app/requests"),
        stat("review", "Designs in review", Design.objects.filter(architect=u, status="submitted").count(), "/app/designs"),
        stat("revisions", "Revisions requested", Design.objects.filter(architect=u, status="revision_requested").count(), "/app/designs"),
        stat("approved", "Approved designs", Design.objects.filter(architect=u, status="approved").count(), "/app/designs"),
        stat("projects", "Projects supported", Project.objects.filter(architect=u).count(), "/app/projects"),
        stat("fees", "Fees received", total(Payment.objects.filter(payee=u, status="confirmed")), "/app/payments", money=True),
    ]


def admin_stats(u):
    return [
        stat("users", "Total users", User.objects.count(), "/app/admin/users"),
        stat("verification", "Awaiting verification", User.objects.filter(role__in=Role.PROVIDERS, verification_status="pending").count(), "/app/admin/users"),
        stat("review", "Listings to review", Property.objects.filter(status="pending").count(), "/app/admin/listings"),
        stat("live", "Live listings", Property.objects.filter(status="approved").count(), "/app/admin/listings"),
        stat("requests", "Construction requests", ConstructionRequest.objects.count(), "/app/requests"),
        stat("projects", "Active projects", Project.objects.filter(status__in=ACTIVE_PROJECTS).count(), "/app/projects"),
        stat("transactions", "Confirmed transactions", total(Payment.objects.filter(status="confirmed")), "/app/payments", money=True),
        stat("sales", "Property sales value", total(Offer.objects.filter(status="completed")), "/app/offers", money=True),
    ]


BUILDERS = {
    Role.BUYER: buyer_stats, Role.SELLER: seller_stats, Role.BROKER: broker_stats,
    Role.CONSTRUCTION: construction_stats, Role.ARCHITECT: architect_stats, Role.ADMIN: admin_stats,
}


def breakdown(model, choices):
    counts = dict(model.objects.values_list("status").annotate(n=Count("id")))
    return [{"key": k, "label": label, "value": counts.get(k, 0)} for k, label in choices]


@api_view(["GET"])
def dashboard(request):
    user = request.user
    role = Role.ADMIN if user.is_superuser else user.role
    if role == Role.ADMIN and not user.can_open("overview"):
        return Response({"role": role, "stats": []})
    data = {"role": role, "stats": BUILDERS[role](user)}
    if role == Role.ADMIN:
        counts = dict(User.objects.values_list("role").annotate(n=Count("id")))
        data["breakdowns"] = {
            "Users by role": [{"key": k, "label": label, "value": counts.get(k, 0)} for k, label in Role.CHOICES],
            "Listings by status": breakdown(Property, Property.Status.choices),
            "Projects by status": breakdown(Project, Project.Status.choices),
        }
        data["recent_activity"] = ActivityLogSerializer(
            ActivityLog.objects.select_related("actor")[:10] if user.can_open("activity") else [], many=True).data
    return Response(data)


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    User.objects.exists()  # touches the database
    return Response({"status": "ok", "project": "BuildSense"})
