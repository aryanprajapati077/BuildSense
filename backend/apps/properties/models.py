from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

User = settings.AUTH_USER_MODEL


class Property(models.Model):
    class Type(models.TextChoices):
        HOUSE = "house", "Independent house"
        APARTMENT = "apartment", "Apartment"
        VILLA = "villa", "Villa"
        PLOT = "plot", "Plot / Land"
        COMMERCIAL = "commercial", "Commercial"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Live"
        REJECTED = "rejected", "Rejected"
        UNDER_OFFER = "under_offer", "Under offer"
        SOLD = "sold", "Sold"
        ARCHIVED = "archived", "Archived"

    PUBLIC_STATUSES = (Status.APPROVED, Status.UNDER_OFFER, Status.SOLD)

    seller = models.ForeignKey(User, on_delete=models.PROTECT, related_name="properties")
    broker = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_properties")
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")

    title = models.CharField(max_length=200)
    description = models.TextField()
    property_type = models.CharField(max_length=20, choices=Type.choices, db_index=True)
    price = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    area_sqft = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    bedrooms = models.PositiveSmallIntegerField(default=0)
    bathrooms = models.PositiveSmallIntegerField(default=0)
    floors = models.PositiveSmallIntegerField(default=1)
    year_built = models.PositiveSmallIntegerField(null=True, blank=True)
    furnishing = models.CharField(max_length=30, blank=True)
    facing = models.CharField(max_length=30, blank=True)
    amenities = models.JSONField(default=list, blank=True)

    address = models.CharField(max_length=255)
    locality = models.CharField(max_length=120, blank=True)
    city = models.CharField(max_length=100, db_index=True)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=12, blank=True)

    cover_image = models.ImageField(upload_to="properties/", null=True, blank=True)
    cover_image_url = models.URLField(blank=True, max_length=500)

    commission_rate = models.DecimalField(
        max_digits=4, decimal_places=2, default=Decimal("2.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("10"))],
        help_text="Broker commission as % of the sale price.",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    review_note = models.CharField(max_length=255, blank=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    is_featured = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_featured", "-created_at"]
        verbose_name_plural = "properties"
        indexes = [models.Index(fields=["status", "city", "property_type"])]

    def __str__(self):
        return self.title

    @property
    def contact_person(self):
        """Broker handles enquiries when one is assigned; otherwise the seller does."""
        return self.broker or self.seller

    def is_party(self, user):
        return user.pk in (self.seller_id, self.broker_id)


class PropertyImage(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="properties/")
    caption = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class SavedProperty(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="saved_properties")
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "property"], name="unique_saved_property")]


class Enquiry(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        VISIT_SCHEDULED = "visit_scheduled", "Visit scheduled"
        NEGOTIATING = "negotiating", "Negotiating"
        CLOSED = "closed", "Closed"

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="enquiries")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="enquiries")
    assigned_to = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_enquiries")
    message = models.TextField()
    contact_phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)
    response = models.TextField(blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    thread = models.ForeignKey("communication.Thread", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "enquiries"


class SiteVisit(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="site_visits")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="site_visits")
    host = models.ForeignKey(User, on_delete=models.CASCADE, related_name="hosted_visits")
    enquiry = models.ForeignKey(Enquiry, null=True, blank=True, on_delete=models.SET_NULL, related_name="visits")
    scheduled_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    buyer_note = models.TextField(blank=True)
    host_note = models.TextField(blank=True)
    feedback = models.TextField(blank=True)
    rating = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scheduled_at"]


class Offer(models.Model):
    """A buyer's purchase offer. Accepting one reserves the property; completing it marks the sale."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"
        COMPLETED = "completed", "Sale completed"

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="offers")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="offers")
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    message = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    response_note = models.CharField(max_length=255, blank=True)
    responded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    responded_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class Commission(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"

    broker = models.ForeignKey(User, on_delete=models.PROTECT, related_name="commissions")
    offer = models.OneToOneField(Offer, on_delete=models.PROTECT, related_name="commission")
    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="commissions")
    sale_amount = models.DecimalField(max_digits=14, decimal_places=2)
    rate = models.DecimalField(max_digits=4, decimal_places=2)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Referral(models.Model):
    """A broker connecting a buyer with a property (seller) or a service provider."""

    broker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="referrals_made")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="referrals_received")
    property = models.ForeignKey(Property, null=True, blank=True, on_delete=models.CASCADE, related_name="referrals")
    provider = models.ForeignKey(User, null=True, blank=True, on_delete=models.CASCADE, related_name="referred_in")
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
