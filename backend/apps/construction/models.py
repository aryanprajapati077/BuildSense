from decimal import Decimal

from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum

from buildsense.uploads import design_path, progress_path, receipt_path

User = settings.AUTH_USER_MODEL
MONEY = {"max_digits": 14, "decimal_places": 2}
POSITIVE = [MinValueValidator(Decimal("0"))]


class ConstructionRequest(models.Model):
    """A buyer's request to build a house. Shared with one architect and the companies it is sent to."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_DESIGN = "in_design", "In design"
        DESIGN_APPROVED = "design_approved", "Design approved"
        QUOTED = "quoted", "Quotations received"
        CONTRACTED = "contracted", "Contracted"
        CANCELLED = "cancelled", "Cancelled"

    class ArchitectStatus(models.TextChoices):
        NONE = "none", "Not assigned"
        INVITED = "invited", "Invited"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    class Style(models.TextChoices):
        MODERN = "modern", "Modern"
        CONTEMPORARY = "contemporary", "Contemporary"
        TRADITIONAL = "traditional", "Traditional"
        MINIMALIST = "minimalist", "Minimalist"
        COLONIAL = "colonial", "Colonial"
        OTHER = "other", "Other"

    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="construction_requests")
    title = models.CharField(max_length=200)
    requirements = models.TextField()
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, db_index=True)
    state = models.CharField(max_length=100, blank=True)
    plot_area_sqft = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    built_up_area_sqft = models.PositiveIntegerField(null=True, blank=True)
    floors = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(50)])
    bedrooms = models.PositiveSmallIntegerField(default=2)
    bathrooms = models.PositiveSmallIntegerField(default=2)
    style = models.CharField(max_length=20, choices=Style.choices, default=Style.MODERN)
    budget_min = models.DecimalField(**MONEY, validators=POSITIVE)
    budget_max = models.DecimalField(**MONEY, validators=POSITIVE)
    preferred_start_date = models.DateField(null=True, blank=True)

    needs_plot = models.BooleanField(default=False, help_text="Buyer still needs land; sellers' plots can be linked.")
    plot = models.ForeignKey("properties.Property", null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="construction_requests")

    architect = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_requests")
    architect_status = models.CharField(max_length=10, choices=ArchitectStatus.choices, default=ArchitectStatus.NONE)
    companies = models.ManyToManyField(User, blank=True, related_name="received_requests")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def is_closed(self):
        return self.status in (self.Status.CONTRACTED, self.Status.CANCELLED)


class Design(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Awaiting review"
        REVISION_REQUESTED = "revision_requested", "Revision requested"
        APPROVED = "approved", "Approved"
        SUPERSEDED = "superseded", "Superseded"

    request = models.ForeignKey(ConstructionRequest, on_delete=models.CASCADE, related_name="designs")
    architect = models.ForeignKey(User, on_delete=models.PROTECT, related_name="designs")
    version = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    built_up_area_sqft = models.PositiveIntegerField(null=True, blank=True)
    floors = models.PositiveSmallIntegerField(default=1)
    room_layout = models.TextField(blank=True, help_text="Room-by-room floor plan summary.")
    technical_notes = models.TextField(blank=True, help_text="Structural / technical guidance.")
    floor_plan = models.FileField(upload_to=design_path, null=True, blank=True)
    attachment_url = models.URLField(blank=True, max_length=500)
    design_fee = models.DecimalField(**MONEY, default=Decimal("0"), validators=POSITIVE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    buyer_feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-version"]
        constraints = [models.UniqueConstraint(fields=["request", "version"], name="unique_design_version")]

    @property
    def estimated_material_cost(self):
        return sum((m.amount for m in self.materials.all()), Decimal("0"))


class MaterialEstimate(models.Model):
    class Category(models.TextChoices):
        CEMENT = "cement", "Cement & concrete"
        STEEL = "steel", "Steel"
        BRICKS = "bricks", "Bricks / blocks"
        SAND = "sand", "Sand & aggregate"
        WOOD = "wood", "Wood & doors"
        ELECTRICAL = "electrical", "Electrical"
        PLUMBING = "plumbing", "Plumbing"
        FINISHING = "finishing", "Tiles, paint & finishing"
        OTHER = "other", "Other"

    design = models.ForeignKey(Design, on_delete=models.CASCADE, related_name="materials")
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    item = models.CharField(max_length=150)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, validators=POSITIVE)
    unit = models.CharField(max_length=30)
    unit_rate = models.DecimalField(**MONEY, validators=POSITIVE)

    class Meta:
        ordering = ["category", "id"]

    @property
    def amount(self):
        return (self.quantity * self.unit_rate).quantize(Decimal("0.01"))


class Quotation(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    request = models.ForeignKey(ConstructionRequest, on_delete=models.CASCADE, related_name="quotations")
    company = models.ForeignKey(User, on_delete=models.PROTECT, related_name="quotations")
    design = models.ForeignKey(Design, null=True, blank=True, on_delete=models.SET_NULL, related_name="quotations")
    material_cost = models.DecimalField(**MONEY, validators=POSITIVE)
    labour_cost = models.DecimalField(**MONEY, validators=POSITIVE)
    other_cost = models.DecimalField(**MONEY, default=Decimal("0"), validators=POSITIVE)
    total_amount = models.DecimalField(**MONEY, editable=False)
    duration_weeks = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    proposed_start_date = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    scope = models.TextField()
    payment_terms = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    response_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        self.total_amount = (self.material_cost or 0) + (self.labour_cost or 0) + (self.other_cost or 0)
        super().save(*args, **kwargs)


class Project(models.Model):
    class Status(models.TextChoices):
        PLANNING = "planning", "Planning"
        IN_PROGRESS = "in_progress", "In progress"
        ON_HOLD = "on_hold", "On hold"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class Stage(models.TextChoices):
        SITE_PREP = "site_prep", "Site preparation"
        FOUNDATION = "foundation", "Foundation"
        STRUCTURE = "structure", "Structure & walls"
        ROOFING = "roofing", "Roofing / slab"
        MEP = "mep", "Electrical & plumbing"
        FINISHING = "finishing", "Finishing"
        HANDOVER = "handover", "Handover"

    request = models.OneToOneField(ConstructionRequest, null=True, blank=True, on_delete=models.SET_NULL, related_name="project")
    quotation = models.OneToOneField(Quotation, null=True, blank=True, on_delete=models.SET_NULL, related_name="project")
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="buyer_projects")
    company = models.ForeignKey(User, on_delete=models.PROTECT, related_name="company_projects")
    architect = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="architect_projects")
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    budget = models.DecimalField(**MONEY, validators=POSITIVE, help_text="Contract value agreed with the buyer.")
    start_date = models.DateField(null=True, blank=True)
    expected_end_date = models.DateField(null=True, blank=True)
    actual_end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNING, db_index=True)
    stage = models.CharField(max_length=20, choices=Stage.choices, default=Stage.SITE_PREP)
    progress_percent = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def is_member(self, user):
        return user.pk in (self.buyer_id, self.company_id, self.architect_id)

    @property
    def total_expenses(self):
        return self.expenses.aggregate(s=Sum("amount"))["s"] or Decimal("0")

    def payment_totals(self):
        from apps.payments.models import Payment

        rows = dict(self.payments.exclude(status=Payment.Status.CANCELLED).values_list("status").annotate(s=Sum("amount")))
        return {
            "requested": sum(rows.values(), Decimal("0")),
            "paid": rows.get(Payment.Status.CONFIRMED, Decimal("0")),
            "awaiting_confirmation": rows.get(Payment.Status.PAID, Decimal("0")),
        }


class ProgressUpdate(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="updates")
    author = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    stage = models.CharField(max_length=20, choices=Project.Stage.choices)
    progress_percent = models.PositiveSmallIntegerField(validators=[MaxValueValidator(100)])
    note = models.TextField()
    photo = models.ImageField(upload_to=progress_path, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Expense(models.Model):
    class Category(models.TextChoices):
        MATERIALS = "materials", "Materials"
        LABOUR = "labour", "Labour"
        EQUIPMENT = "equipment", "Equipment"
        PERMITS = "permits", "Permits & fees"
        TRANSPORT = "transport", "Transport"
        SUBCONTRACT = "subcontract", "Subcontractor"
        OTHER = "other", "Other"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="expenses")
    category = models.CharField(max_length=20, choices=Category.choices)
    description = models.CharField(max_length=255)
    vendor = models.CharField(max_length=150, blank=True)
    amount = models.DecimalField(**MONEY, validators=[MinValueValidator(Decimal("0.01"))])
    date = models.DateField()
    receipt = models.FileField(
        upload_to=receipt_path, null=True, blank=True,
        validators=[FileExtensionValidator(["pdf", "png", "jpg", "jpeg", "webp"])])
    recorded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]
