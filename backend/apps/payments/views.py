from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.communication.services import log_activity, notify
from apps.construction.models import Project
from apps.properties.models import Offer
from buildsense.money import inr
from buildsense.permissions import IsActiveAccount, is_admin

from .models import Payment
from .serializers import PaymentSerializer


def require(condition, message="You do not have permission to perform this action."):
    if not condition:
        raise PermissionDenied(message)


def require_state(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


def committed(qs):
    return qs.exclude(status=Payment.Status.CANCELLED).aggregate(s=Sum("amount"))["s"] or 0


class PaymentViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated, IsActiveAccount]
    filterset_fields = ["status", "purpose", "project", "offer"]
    search_fields = ["title", "reference"]
    ordering_fields = ["created_at", "amount", "due_date"]

    def get_queryset(self):
        user = self.request.user
        qs = Payment.objects.select_related("payer", "payee", "project", "offer__property", "design__request")
        if is_admin(user):
            return qs
        return qs.filter(Q(payer=user) | Q(payee=user))

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        data = serializer.validated_data
        project, offer = data.get("project"), data.get("offer")
        require_state(bool(project) != bool(offer), "A payment must belong to either a project or a property offer.")

        if project:
            project = Project.objects.select_for_update().get(pk=project.pk)
            require(user.pk in (project.company_id, project.buyer_id), "You are not part of this project's payments.")
            require_state(project.status != Project.Status.CANCELLED, "This project was cancelled.")
            payer, payee = project.buyer, project.company
            limit, existing = project.budget, committed(project.payments.all())
            purpose = Payment.Purpose.MILESTONE
        else:
            offer = Offer.objects.select_for_update(of=("self",)).select_related("property__seller", "property__broker").get(pk=offer.pk)
            prop = offer.property
            require(user.pk == offer.buyer_id or prop.is_party(user), "You are not part of this sale.")
            require_state(offer.status in (Offer.Status.ACCEPTED, Offer.Status.COMPLETED),
                          "Payments are recorded after an offer is accepted.")
            payer, payee = offer.buyer, prop.seller
            limit, existing = offer.amount, committed(offer.payments.all())
            purpose = Payment.Purpose.PROPERTY

        remaining = limit - existing
        require_state(data["amount"] <= remaining, f"Amount exceeds the unbilled balance of {inr(remaining)}.")

        # The payer recording a payment they already made goes straight to "paid".
        already_paid = user.pk == payer.pk
        require_state(not already_paid or data.get("method"), "Choose how you paid.")
        extra = {"status": Payment.Status.PAID, "paid_at": timezone.now()} if already_paid else {
            "method": "", "reference": ""}
        payment = serializer.save(payer=payer, payee=payee, purpose=purpose, created_by=user, **extra)

        other = payee if already_paid else payer
        notify([other], "Payment recorded" if already_paid else "Payment requested",
               f"{payment.title}: {inr(payment.amount)}", kind="payment", link="/app/payments", email=True)
        log_activity(user, "payment.paid" if already_paid else "payment.requested", payment,
                     f"{payment.title} {inr(payment.amount)}")

    def _respond(self, payment):
        return Response(self.get_serializer(payment).data)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        payment = self.get_object()
        require(request.user == payment.payer, "Only the payer can mark this as paid.")
        require_state(payment.status == Payment.Status.REQUESTED, "This payment is not due.")
        method = request.data.get("method")
        require_state(method in Payment.Method.values, "Choose how you paid.")
        payment.method = method
        payment.reference = str(request.data.get("reference", ""))[:100]
        payment.status = Payment.Status.PAID
        payment.paid_at = timezone.now()
        payment.save()
        notify([payment.payee], "Payment sent", f"{payment.payer.display_name} paid {inr(payment.amount)}. Please confirm.",
               kind="payment", link="/app/payments", email=True)
        log_activity(request.user, "payment.paid", payment, f"{payment.title} {inr(payment.amount)}")
        return self._respond(payment)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        payment = self.get_object()
        require(request.user == payment.payee, "Only the receiver can confirm a payment.")
        require_state(payment.status == Payment.Status.PAID, "There is no payment to confirm.")
        payment.status = Payment.Status.CONFIRMED
        payment.confirmed_at = timezone.now()
        payment.save()
        notify([payment.payer], "Payment confirmed", f"{payment.title}: {inr(payment.amount)}", kind="payment",
               link="/app/payments")
        log_activity(request.user, "payment.confirmed", payment, f"{payment.title} {inr(payment.amount)}")
        return self._respond(payment)

    @action(detail=True, methods=["post"])
    def dispute(self, request, pk=None):
        """Receiver has not got the money: send it back to 'due'."""
        payment = self.get_object()
        require(request.user == payment.payee, "Only the receiver can do this.")
        require_state(payment.status == Payment.Status.PAID, "There is no payment to dispute.")
        payment.status = Payment.Status.REQUESTED
        payment.note = str(request.data.get("note") or "Not received")[:255]
        payment.paid_at = None
        payment.save()
        notify([payment.payer], "Payment not received", f"{payment.title}: {payment.note}", kind="payment",
               link="/app/payments")
        log_activity(request.user, "payment.disputed", payment, f"{payment.title} disputed")
        return self._respond(payment)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        payment = self.get_object()
        require(request.user == payment.created_by or is_admin(request.user), "Only the creator can cancel this.")
        require_state(payment.status == Payment.Status.REQUESTED, "Only unpaid requests can be cancelled.")
        payment.status = Payment.Status.CANCELLED
        payment.save()
        notify([payment.payer, payment.payee], "Payment request cancelled", payment.title, kind="payment",
               link="/app/payments")
        return self._respond(payment)
