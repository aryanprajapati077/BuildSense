"""Monthly trends, funnels and breakdowns for the admin console."""

from datetime import datetime

from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.construction.models import ConstructionRequest, Design, Project, Quotation
from apps.payments.models import Payment
from apps.properties.models import Enquiry, Offer, Property, SiteVisit
from buildsense.permissions import IsAdminRole, Role

User = get_user_model()


def month_starts(count):
    """The last `count` month starts (oldest first), including the current month."""
    today = timezone.localdate()
    year, month = today.year, today.month
    starts = []
    for _ in range(count):
        starts.append(timezone.make_aware(datetime(year, month, 1)))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return starts[::-1]


def monthly(queryset, field, starts, aggregate=None):
    rows = (queryset.filter(**{f"{field}__gte": starts[0]})
            .annotate(month=TruncMonth(field)).values("month").order_by()
            .annotate(value=aggregate or Count("id")))
    found = {(r["month"].year, r["month"].month): r["value"] or 0 for r in rows}
    return [float(found.get((s.year, s.month), 0)) for s in starts]


def labelled(queryset, field, labels=None, limit=None):
    rows = queryset.values(field).order_by().annotate(value=Count("id")).order_by("-value", field)
    if limit:
        rows = rows[:limit]
    return [{"key": r[field], "label": (labels or {}).get(r[field], r[field]), "value": r["value"]} for r in rows]


@api_view(["GET"])
@permission_classes([IsAdminRole])
def analytics(request):
    try:
        months = min(max(int(request.query_params.get("months", 12)), 3), 24)
    except ValueError:
        months = 12
    starts = month_starts(months)
    confirmed = Payment.objects.filter(status=Payment.Status.CONFIRMED)

    money = [
        {"key": key, "label": label,
         "values": monthly(confirmed.filter(purpose__in=purposes), "confirmed_at", starts, Sum("amount"))}
        for key, label, purposes in (
            ("property", "Property purchases", [Payment.Purpose.PROPERTY]),
            ("milestone", "Construction", [Payment.Purpose.MILESTONE]),
            ("fees", "Design & other", [Payment.Purpose.DESIGN_FEE, Payment.Purpose.OTHER]),
        )
    ]
    series = {
        "users": monthly(User.objects.all(), "date_joined", starts),
        "listings": monthly(Property.objects.all(), "created_at", starts),
        "enquiries": monthly(Enquiry.objects.all(), "created_at", starts),
        "requests": monthly(ConstructionRequest.objects.all(), "created_at", starts),
        "sales": monthly(Offer.objects.filter(status=Offer.Status.COMPLETED), "completed_at", starts, Sum("amount")),
        "transactions": [sum(group) for group in zip(*(m["values"] for m in money))],
    }

    # Funnels count distinct records that reached each step, so each step is a subset of the one before.
    since = starts[0]
    enquiries = Enquiry.objects.filter(created_at__gte=since)
    pairs = set(enquiries.values_list("buyer_id", "property_id"))
    visited = pairs & set(SiteVisit.objects.values_list("buyer_id", "property_id"))
    offered = visited & set(Offer.objects.values_list("buyer_id", "property_id"))
    bought = offered & set(Offer.objects.filter(status=Offer.Status.COMPLETED).values_list("buyer_id", "property_id"))

    requests = ConstructionRequest.objects.filter(created_at__gte=since)
    ids = set(requests.values_list("id", flat=True))
    designed = ids & set(Design.objects.values_list("request_id", flat=True))
    quoted = designed & set(Quotation.objects.values_list("request_id", flat=True))
    contracted = quoted & set(Project.objects.exclude(request=None).values_list("request_id", flat=True))

    def steps(*items):
        return [{"label": label, "value": len(value)} for label, value in items]

    return Response({
        "months": [s.strftime("%Y-%m") for s in starts],
        "money": money,
        "series": series,
        "funnels": {
            "buying": steps(("Enquired", pairs), ("Visit booked", visited), ("Offer made", offered), ("Bought", bought)),
            "building": steps(("Requested", ids), ("Designed", designed), ("Quoted", quoted), ("Contracted", contracted)),
        },
        "breakdowns": {
            "cities": labelled(Property.objects.exclude(status=Property.Status.ARCHIVED), "city", limit=6),
            "types": labelled(Property.objects.all(), "property_type", dict(Property.Type.choices)),
            "roles": labelled(User.objects.all(), "role", dict(Role.CHOICES)),
            "projects": labelled(Project.objects.all(), "status", dict(Project.Status.choices)),
        },
        "queues": {
            "verification": User.objects.filter(
                role__in=Role.PROVIDERS, verification_status=User.VerificationStatus.PENDING).count(),
            "listings": Property.objects.filter(status=Property.Status.PENDING).count(),
            "payments": Payment.objects.filter(status=Payment.Status.PAID).count(),
        },
    })
