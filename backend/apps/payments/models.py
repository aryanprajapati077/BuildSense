from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

User = settings.AUTH_USER_MODEL


class Payment(models.Model):
    """
    A payment record between two users. BuildSense tracks the money trail
    (requested -> paid -> confirmed by the receiver); it does not move funds itself.
    """

    class Purpose(models.TextChoices):
        MILESTONE = "milestone", "Construction milestone"
        DESIGN_FEE = "design_fee", "Design fee"
        PROPERTY = "property", "Property purchase"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Due"
        PAID = "paid", "Paid — awaiting confirmation"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    class Method(models.TextChoices):
        BANK = "bank_transfer", "Bank transfer"
        UPI = "upi", "UPI"
        CHEQUE = "cheque", "Cheque"
        CARD = "card", "Card"
        CASH = "cash", "Cash"

    project = models.ForeignKey("construction.Project", null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    offer = models.ForeignKey("properties.Offer", null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    design = models.ForeignKey("construction.Design", null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    payer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="payments_made")
    payee = models.ForeignKey(User, on_delete=models.PROTECT, related_name="payments_received")
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    title = models.CharField(max_length=200)
    purpose = models.CharField(max_length=20, choices=Purpose.choices, default=Purpose.OTHER)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    method = models.CharField(max_length=20, choices=Method.choices, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    note = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_amount_positive")]

    def __str__(self):
        return f"{self.title} ({self.amount})"
