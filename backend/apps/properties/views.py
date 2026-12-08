from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_image_file_extension
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.communication.models import Message, Thread
from apps.communication.services import log_activity, notify
from buildsense.money import inr
from buildsense.permissions import HasRole, IsActiveAccount, IsAdminRole, Role, is_admin

from .filters import PropertyFilter
from .models import Commission, Enquiry, Offer, Property, PropertyImage, Referral, SavedProperty, SiteVisit
from .serializers import (
    CommissionSerializer,
    EnquirySerializer,
    OfferSerializer,
    PropertyImageSerializer,
    PropertySerializer,
    ReferralSerializer,
    SiteVisitSerializer,
)
from .services import complete_sale

User = get_user_model()
ADMINS = lambda: User.objects.admins_with("listings")  # noqa: E731


def require(condition, message="You do not have permission to perform this action."):
    if not condition:
        raise PermissionDenied(message)


def require_state(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


# --------------------------------------------------------------------------- properties
class PropertyViewSet(viewsets.ModelViewSet):
    serializer_class = PropertySerializer
    filterset_class = PropertyFilter
    search_fields = ["title", "description", "city", "locality", "address"]
    ordering_fields = ["price", "area_sqft", "created_at", "views_count"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        if self.action == "create":
            return [HasRole.of(Role.SELLER, Role.BROKER)(), IsActiveAccount()]
        if self.action in ("approve", "reject", "feature"):
            return [IsAdminRole()]
        return [permissions.IsAuthenticated(), IsActiveAccount()]

    def get_queryset(self):
        user = self.request.user
        qs = Property.objects.select_related("seller", "broker").prefetch_related("images")
        scope = self.request.query_params.get("scope")

        if scope == "mine" and user.is_authenticated:
            if not is_admin(user):
                qs = qs.filter(Q(seller=user) | Q(broker=user))
            return qs.annotate(enquiry_count=Count("enquiries", distinct=True))
        if scope == "saved" and user.is_authenticated:
            return qs.filter(saved_by__user=user)
        if scope == "review" and is_admin(user):
            return qs.annotate(enquiry_count=Count("enquiries", distinct=True))

        if self.action == "list":
            # Public marketplace shows live listings (and sold ones only when explicitly requested).
            requested = self.request.query_params.getlist("status")
            allowed = [s for s in requested if s in Property.PUBLIC_STATUSES] or [
                Property.Status.APPROVED, Property.Status.UNDER_OFFER
            ]
            return qs.filter(status__in=allowed)

        # Detail and actions: public listings, or anything the user is a party to.
        if is_admin(user):
            return qs
        visible = Q(status__in=Property.PUBLIC_STATUSES)
        if user.is_authenticated:
            visible |= Q(seller=user) | Q(broker=user)
        return qs.filter(visible)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = self.request.user
        if user.is_authenticated:
            context["saved_ids"] = set(SavedProperty.objects.filter(user=user).values_list("property_id", flat=True))
        return context

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if not (request.user.is_authenticated and instance.is_party(request.user)):
            Property.objects.filter(pk=instance.pk).update(views_count=F("views_count") + 1)
        return Response(self.get_serializer(instance).data)

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == Role.SELLER:
            prop = serializer.save(seller=user, created_by=user, status=Property.Status.PENDING)
        elif user.role == Role.BROKER:
            prop = serializer.save(broker=user, created_by=user, status=Property.Status.PENDING)
        else:  # admin creating on behalf of a seller
            if not serializer.validated_data.get("seller"):
                raise ValidationError({"seller_id": "A seller is required."})
            prop = serializer.save(created_by=user, status=Property.Status.PENDING)

        notify(ADMINS(), "Listing awaiting approval", f"{prop.title} in {prop.city} needs review.", kind="listing",
               link="/app/admin/listings")
        if prop.broker and prop.broker != user:
            notify([prop.broker], "You were assigned a listing", prop.title, kind="listing", link=f"/app/listings/{prop.pk}")
        if prop.seller != user:
            notify([prop.seller], "A broker listed your property", f"{user.display_name} listed {prop.title}.",
                   kind="listing", link=f"/app/listings/{prop.pk}")
        log_activity(user, "property.created", prop, f"{user.display_name} listed {prop.title}")

    def perform_update(self, serializer):
        user = self.request.user
        prop = serializer.instance
        require(is_admin(user) or prop.is_party(user))
        require_state(prop.status not in (Property.Status.SOLD,), "Sold listings cannot be edited.")
        data = serializer.validated_data
        if "seller" in data and data["seller"] != prop.seller:
            require(is_admin(user), "Only an admin can change the seller of a listing.")
        if "broker" in data and data["broker"] != prop.broker:
            require(is_admin(user) or user == prop.seller, "Only the seller can choose the broker.")

        old_broker = prop.broker
        extra = {}
        if prop.status == Property.Status.REJECTED:
            extra = {"status": Property.Status.PENDING, "review_note": ""}
        prop = serializer.save(**extra)

        if prop.broker and prop.broker != old_broker:
            notify([prop.broker], "You were assigned a listing", f"{prop.seller.display_name} assigned {prop.title} to you.",
                   kind="listing", link=f"/app/listings/{prop.pk}")
        if extra:
            notify(ADMINS(), "Listing resubmitted", f"{prop.title} was updated and needs review.", kind="listing",
                   link="/app/admin/listings")
        log_activity(user, "property.updated", prop, f"{user.display_name} updated {prop.title}")

    def perform_destroy(self, instance):
        user = self.request.user
        require(is_admin(user) or instance.seller == user or instance.created_by == user)
        if instance.offers.exists():
            instance.status = Property.Status.ARCHIVED
            instance.save(update_fields=["status", "updated_at"])
        else:
            instance.delete()
        log_activity(user, "property.removed", None, f"{user.display_name} removed {instance.title}")

    # --- admin review -----------------------------------------------------
    def _review(self, request, approve):
        prop = self.get_object()
        require_state(prop.status in (Property.Status.PENDING, Property.Status.REJECTED, Property.Status.APPROVED),
                      "This listing cannot be reviewed in its current state.")
        prop.status = Property.Status.APPROVED if approve else Property.Status.REJECTED
        prop.review_note = request.data.get("note", "")[:255]
        prop.reviewed_by = request.user
        prop.reviewed_at = timezone.now()
        prop.save()
        title = "Listing approved" if approve else "Listing needs changes"
        msg = f"{prop.title} is now live." if approve else f"{prop.title} was not approved. {prop.review_note}".strip()
        notify([prop.seller, prop.broker], title, msg, kind="listing", link=f"/app/listings/{prop.pk}")
        log_activity(request.user, "property.approved" if approve else "property.rejected", prop, f"{title}: {prop.title}")
        return Response(self.get_serializer(prop).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._review(request, True)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._review(request, False)

    @action(detail=True, methods=["post"])
    def feature(self, request, pk=None):
        prop = self.get_object()
        prop.is_featured = not prop.is_featured
        prop.save(update_fields=["is_featured"])
        return Response(self.get_serializer(prop).data)

    # --- party actions ----------------------------------------------------
    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def images(self, request, pk=None):
        prop = self.get_object()
        require(is_admin(request.user) or prop.is_party(request.user))
        files = request.FILES.getlist("images") or request.FILES.getlist("image")
        require_state(files, "Attach at least one image.")
        validator = serializers.ImageField()
        for f in files[:10]:
            if f.size > 8 * 1024 * 1024:
                raise ValidationError({"detail": f"{f.name} is larger than 8 MB."})
            try:
                validator.to_internal_value(f)  # Pillow verifies the real file contents
                validate_image_file_extension(f)  # and the name must not be .html, .svg, …
            except (ValidationError, DjangoValidationError):
                raise ValidationError({"detail": f"{f.name} is not a valid image."})
            f.seek(0)
        created = []
        for f in files[:10]:
            created.append(PropertyImage.objects.create(property=prop, image=f, caption=request.data.get("caption", "")))
        if not prop.cover_image and created:
            prop.cover_image = created[0].image
            prop.save(update_fields=["cover_image"])
        return Response(PropertyImageSerializer(created, many=True, context={"request": request}).data, status=201)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        prop = self.get_object()
        require(is_admin(request.user) or prop.is_party(request.user))
        require_state(prop.status != Property.Status.SOLD, "Sold listings cannot be archived.")
        prop.status = Property.Status.ARCHIVED
        prop.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(prop).data)

    @action(detail=True, methods=["post", "delete"], url_path="save")
    def toggle_save(self, request, pk=None):
        prop = self.get_object()
        if request.method == "DELETE":
            SavedProperty.objects.filter(user=request.user, property=prop).delete()
            return Response({"saved": False})
        SavedProperty.objects.get_or_create(user=request.user, property=prop)
        return Response({"saved": True})


# --------------------------------------------------------------------------- enquiries
def party_filter(user, prefix=""):
    """Records the user takes part in on the seller/broker side of a property."""
    return Q(**{f"{prefix}property__seller": user}) | Q(**{f"{prefix}property__broker": user})


class EnquiryViewSet(viewsets.ModelViewSet):
    serializer_class = EnquirySerializer
    http_method_names = ["get", "post", "head", "options"]
    filterset_fields = ["status", "property"]
    search_fields = ["message", "property__title", "buyer__first_name", "buyer__last_name"]
    ordering_fields = ["created_at", "status"]

    def get_permissions(self):
        if self.action == "create":
            return [HasRole.of(Role.BUYER)(), IsActiveAccount()]
        return [permissions.IsAuthenticated(), IsActiveAccount()]

    def get_queryset(self):
        user = self.request.user
        qs = Enquiry.objects.select_related("property", "buyer", "assigned_to")
        if is_admin(user):
            return qs
        if user.role == Role.BUYER:
            return qs.filter(buyer=user)
        return qs.filter(Q(assigned_to=user) | party_filter(user)).distinct()

    @transaction.atomic
    def perform_create(self, serializer):
        buyer = self.request.user
        prop = serializer.validated_data["property"]
        contact = prop.contact_person
        enquiry = serializer.save(buyer=buyer, assigned_to=contact)

        thread = Thread.objects.create(subject=f"Enquiry: {prop.title}", property=prop, created_by=buyer)
        thread.participants.add(buyer, contact)
        if prop.broker_id and prop.seller_id != contact.pk:
            thread.participants.add(prop.seller)
        Message.objects.create(thread=thread, sender=buyer, body=enquiry.message)
        enquiry.thread = thread
        enquiry.save(update_fields=["thread"])

        notify([contact], "New property enquiry", f"{buyer.display_name} asked about {prop.title}.", kind="enquiry",
               link="/app/enquiries")
        log_activity(buyer, "enquiry.created", enquiry, f"{buyer.display_name} enquired about {prop.title}")

    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        enquiry = self.get_object()
        user = request.user
        require(user == enquiry.assigned_to or enquiry.property.is_party(user) or is_admin(user),
                "Only the seller or broker can respond to this enquiry.")
        response_text = (request.data.get("response") or "").strip()
        new_status = request.data.get("status") or Enquiry.Status.CONTACTED
        require_state(new_status in Enquiry.Status.values, "Invalid status.")
        require_state(response_text or new_status != enquiry.status, "Write a response or change the status.")

        if response_text:
            enquiry.response = response_text
            enquiry.responded_at = timezone.now()
            if enquiry.thread_id:
                Message.objects.create(thread_id=enquiry.thread_id, sender=user, body=response_text)
                Thread.objects.filter(pk=enquiry.thread_id).update(updated_at=timezone.now())
        enquiry.status = new_status
        enquiry.save()
        notify([enquiry.buyer], "Your enquiry was answered", f"{user.display_name} replied about {enquiry.property.title}.",
               kind="enquiry", link="/app/enquiries")
        return Response(self.get_serializer(enquiry).data)


# --------------------------------------------------------------------------- site visits
class SiteVisitViewSet(viewsets.ModelViewSet):
    serializer_class = SiteVisitSerializer
    http_method_names = ["get", "post", "head", "options"]
    filterset_fields = ["status", "property"]
    ordering_fields = ["scheduled_at", "created_at"]

    def get_permissions(self):
        if self.action == "create":
            return [HasRole.of(Role.BUYER)(), IsActiveAccount()]
        return [permissions.IsAuthenticated(), IsActiveAccount()]

    def get_queryset(self):
        user = self.request.user
        qs = SiteVisit.objects.select_related("property", "buyer", "host")
        if is_admin(user):
            return qs
        if user.role == Role.BUYER:
            return qs.filter(buyer=user)
        return qs.filter(Q(host=user) | party_filter(user)).distinct()

    def perform_create(self, serializer):
        buyer = self.request.user
        prop = serializer.validated_data["property"]
        enquiry = serializer.validated_data.get("enquiry")
        if enquiry and (enquiry.buyer != buyer or enquiry.property_id != prop.pk):
            raise ValidationError({"enquiry": "That enquiry is not yours or is about another property."})
        enquiry = enquiry or Enquiry.objects.filter(property=prop, buyer=buyer).first()
        visit = serializer.save(buyer=buyer, host=prop.contact_person, enquiry=enquiry)
        if enquiry and enquiry.status in (Enquiry.Status.NEW, Enquiry.Status.CONTACTED):
            enquiry.status = Enquiry.Status.VISIT_SCHEDULED
            enquiry.save(update_fields=["status", "updated_at"])
        when = timezone.localtime(visit.scheduled_at).strftime("%d %b %Y, %I:%M %p")
        notify([visit.host], "Site visit requested", f"{buyer.display_name} wants to visit {prop.title} on {when}.",
               kind="visit", link="/app/visits")
        log_activity(buyer, "visit.requested", visit, f"Visit requested for {prop.title}")

    def _host_only(self, visit):
        user = self.request.user
        require(user == visit.host or visit.property.is_party(user) or is_admin(user),
                "Only the host can manage this visit.")

    def _transition(self, visit, new_status, title, recipients):
        visit.status = new_status
        visit.save()
        when = timezone.localtime(visit.scheduled_at).strftime("%d %b %Y, %I:%M %p")
        notify(recipients, title, f"{visit.property.title} — {when}", kind="visit", link="/app/visits")
        return Response(self.get_serializer(visit).data)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        visit = self.get_object()
        self._host_only(visit)
        require_state(visit.status == SiteVisit.Status.REQUESTED, "Only requested visits can be confirmed.")
        visit.host_note = request.data.get("note", visit.host_note)
        return self._transition(visit, SiteVisit.Status.CONFIRMED, "Site visit confirmed", [visit.buyer])

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        visit = self.get_object()
        user = request.user
        require(user == visit.buyer or user == visit.host or visit.property.is_party(user) or is_admin(user))
        require_state(visit.status in (SiteVisit.Status.REQUESTED, SiteVisit.Status.CONFIRMED),
                      "This visit can no longer be rescheduled.")
        when = parse_datetime(str(request.data.get("scheduled_at", "")))
        require_state(when is not None, "Provide a valid scheduled_at date-time.")
        if timezone.is_naive(when):
            when = timezone.make_aware(when)
        require_state(when > timezone.now(), "Choose a date and time in the future.")
        visit.scheduled_at = when
        visit.host_note = request.data.get("note", visit.host_note)
        other = visit.host if user == visit.buyer else visit.buyer
        # Host-proposed times are confirmed; buyer-proposed times need the host's confirmation again.
        new_status = SiteVisit.Status.REQUESTED if user == visit.buyer else SiteVisit.Status.CONFIRMED
        return self._transition(visit, new_status, "Site visit rescheduled", [other])

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        visit = self.get_object()
        self._host_only(visit)
        require_state(visit.status == SiteVisit.Status.CONFIRMED, "Only confirmed visits can be completed.")
        return self._transition(visit, SiteVisit.Status.COMPLETED, "Site visit completed", [visit.buyer])

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        visit = self.get_object()
        user = request.user
        require(user == visit.buyer or user == visit.host or visit.property.is_party(user) or is_admin(user))
        require_state(visit.status in (SiteVisit.Status.REQUESTED, SiteVisit.Status.CONFIRMED),
                      "This visit can no longer be cancelled.")
        visit.host_note = request.data.get("note", visit.host_note)
        other = visit.host if user == visit.buyer else visit.buyer
        return self._transition(visit, SiteVisit.Status.CANCELLED, "Site visit cancelled", [other])

    @action(detail=True, methods=["post"])
    def feedback(self, request, pk=None):
        visit = self.get_object()
        require(request.user == visit.buyer, "Only the buyer can leave feedback.")
        require_state(visit.status == SiteVisit.Status.COMPLETED, "Feedback is available after the visit.")
        rating = request.data.get("rating")
        try:
            rating = int(rating) if rating not in (None, "") else None
        except (TypeError, ValueError):
            rating = 0
        require_state(rating is None or 1 <= rating <= 5, "Rating must be between 1 and 5.")
        visit.feedback = request.data.get("feedback", "")
        visit.rating = rating
        visit.save()
        return Response(self.get_serializer(visit).data)


# --------------------------------------------------------------------------- offers
class OfferViewSet(viewsets.ModelViewSet):
    serializer_class = OfferSerializer
    http_method_names = ["get", "post", "head", "options"]
    filterset_fields = ["status", "property"]
    ordering_fields = ["created_at", "amount"]

    def get_permissions(self):
        if self.action == "create":
            return [HasRole.of(Role.BUYER)(), IsActiveAccount()]
        return [permissions.IsAuthenticated(), IsActiveAccount()]

    def get_queryset(self):
        user = self.request.user
        qs = Offer.objects.select_related("property__seller", "property__broker", "buyer").prefetch_related("payments")
        if is_admin(user):
            return qs
        if user.role == Role.BUYER:
            return qs.filter(buyer=user)
        return qs.filter(party_filter(user))

    def perform_create(self, serializer):
        buyer = self.request.user
        prop = serializer.validated_data["property"]
        if Offer.objects.filter(property=prop, buyer=buyer, status=Offer.Status.PENDING).exists():
            raise ValidationError({"detail": "You already have a pending offer on this property."})
        offer = serializer.save(buyer=buyer)
        Enquiry.objects.filter(property=prop, buyer=buyer).exclude(status=Enquiry.Status.CLOSED).update(
            status=Enquiry.Status.NEGOTIATING)
        notify([prop.seller, prop.broker], "New offer received",
               f"{buyer.display_name} offered {inr(offer.amount)} for {prop.title}.", kind="offer", link="/app/offers")
        log_activity(buyer, "offer.created", offer, f"Offer of {inr(offer.amount)} on {prop.title}")

    def _seller_side(self, offer):
        user = self.request.user
        require(offer.property.is_party(user) or is_admin(user), "Only the seller or broker can do this.")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def accept(self, request, pk=None):
        offer = self.get_object()
        self._seller_side(offer)
        prop = Property.objects.select_for_update().get(pk=offer.property_id)
        require_state(offer.status == Offer.Status.PENDING, "Only pending offers can be accepted.")
        require_state(prop.status == Property.Status.APPROVED, "This property already has an accepted offer.")
        offer.status = Offer.Status.ACCEPTED
        offer.response_note = request.data.get("note", "")[:255]
        offer.responded_by = request.user
        offer.responded_at = timezone.now()
        offer.save()
        prop.status = Property.Status.UNDER_OFFER
        prop.save(update_fields=["status", "updated_at"])

        others = list(Offer.objects.filter(property=prop, status=Offer.Status.PENDING).exclude(pk=offer.pk)
                      .select_related("buyer"))
        Offer.objects.filter(pk__in=[o.pk for o in others]).update(
            status=Offer.Status.REJECTED, response_note="Another offer was accepted.", responded_at=timezone.now())
        notify([o.buyer for o in others], "Offer not accepted", f"Another offer was accepted for {prop.title}.",
               kind="offer", link="/app/offers")
        notify([offer.buyer], "Offer accepted!", f"Your offer for {prop.title} was accepted.", kind="offer",
               link="/app/offers")
        log_activity(request.user, "offer.accepted", offer, f"Offer accepted on {prop.title}")
        return Response(self.get_serializer(offer).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        offer = self.get_object()
        self._seller_side(offer)
        require_state(offer.status == Offer.Status.PENDING, "Only pending offers can be rejected.")
        offer.status = Offer.Status.REJECTED
        offer.response_note = request.data.get("note", "")[:255]
        offer.responded_by = request.user
        offer.responded_at = timezone.now()
        offer.save()
        notify([offer.buyer], "Offer declined", f"Your offer for {offer.property.title} was declined.", kind="offer",
               link="/app/offers")
        return Response(self.get_serializer(offer).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def withdraw(self, request, pk=None):
        offer = self.get_object()
        require(request.user == offer.buyer, "Only the buyer can withdraw an offer.")
        require_state(offer.status in (Offer.Status.PENDING, Offer.Status.ACCEPTED), "This offer cannot be withdrawn.")
        was_accepted = offer.status == Offer.Status.ACCEPTED
        offer.status = Offer.Status.WITHDRAWN
        offer.save()
        if was_accepted:
            Property.objects.filter(pk=offer.property_id, status=Property.Status.UNDER_OFFER).update(
                status=Property.Status.APPROVED)
        notify([offer.property.seller, offer.property.broker], "Offer withdrawn",
               f"{offer.buyer.display_name} withdrew their offer on {offer.property.title}.", kind="offer",
               link="/app/offers")
        return Response(self.get_serializer(offer).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        offer = self.get_object()
        self._seller_side(offer)
        require_state(offer.status == Offer.Status.ACCEPTED, "Only accepted offers can be completed.")
        complete_sale(offer, request.user)
        offer.refresh_from_db()
        return Response(self.get_serializer(offer).data)


class CommissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CommissionSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        user = self.request.user
        qs = Commission.objects.select_related("broker", "property__seller")
        if is_admin(user):
            return qs
        return qs.filter(Q(broker=user) | Q(property__seller=user))

    @action(detail=True, methods=["post"])
    def mark_paid(self, request, pk=None):
        commission = self.get_object()
        require(request.user == commission.property.seller or is_admin(request.user),
                "Only the seller or an admin can mark a commission as paid.")
        require_state(commission.status == Commission.Status.PENDING, "This commission is already paid.")
        commission.status = Commission.Status.PAID
        commission.paid_at = timezone.now()
        commission.save()
        notify([commission.broker], "Commission paid", f"{inr(commission.amount)} for {commission.property.title}.",
               kind="payment", link="/app/commissions")
        log_activity(request.user, "commission.paid", commission, f"Commission paid for {commission.property.title}")
        return Response(self.get_serializer(commission).data)



class ReferralViewSet(viewsets.ModelViewSet):
    serializer_class = ReferralSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.action == "create":
            return [HasRole.of(Role.BROKER)(), IsActiveAccount()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = Referral.objects.select_related("broker", "buyer", "provider", "property")
        if is_admin(user):
            return qs
        return qs.filter(Q(broker=user) | Q(buyer=user))

    def perform_create(self, serializer):
        require(self.request.user.role == Role.BROKER, "Only brokers can send recommendations.")
        referral = serializer.save(broker=self.request.user)
        subject = referral.property.title if referral.property else referral.provider.display_name
        notify([referral.buyer], "A broker recommended something", f"{referral.broker.display_name} suggests {subject}.",
               kind="enquiry", link="/app/recommendations")
        if referral.provider:
            notify([referral.provider], "You were recommended to a buyer",
                   f"{referral.broker.display_name} recommended you.", kind="request", link="/app/dashboard")
        log_activity(referral.broker, "referral.created", referral, f"Recommended {subject}")
