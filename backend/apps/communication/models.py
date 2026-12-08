from django.conf import settings
from django.db import models


class Notification(models.Model):
    """In-app notification. Created whenever a request, quotation, visit, project or payment changes."""

    class Kind(models.TextChoices):
        ENQUIRY = "enquiry", "Enquiry"
        VISIT = "visit", "Site visit"
        OFFER = "offer", "Offer"
        LISTING = "listing", "Listing"
        REQUEST = "request", "Construction request"
        DESIGN = "design", "Design"
        QUOTATION = "quotation", "Quotation"
        PROJECT = "project", "Project"
        PAYMENT = "payment", "Payment"
        MESSAGE = "message", "Message"
        VERIFICATION = "verification", "Verification"
        SYSTEM = "system", "System"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.SYSTEM)
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "-created_at"])]

    def __str__(self):
        return f"{self.user_id}: {self.title}"


class Thread(models.Model):
    """A conversation between two users, optionally about a shared record."""

    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="threads")
    subject = models.CharField(max_length=200)
    property = models.ForeignKey("properties.Property", null=True, blank=True, on_delete=models.SET_NULL, related_name="threads")
    construction_request = models.ForeignKey(
        "construction.ConstructionRequest", null=True, blank=True, on_delete=models.SET_NULL, related_name="threads"
    )
    project = models.ForeignKey("construction.Project", null=True, blank=True, on_delete=models.SET_NULL, related_name="threads")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.subject


class Message(models.Model):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    body = models.TextField()
    read_by = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="read_messages", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class ActivityLog(models.Model):
    """Platform audit trail monitored by admins."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="activities")
    action = models.CharField(max_length=60, db_index=True)
    target_type = models.CharField(max_length=60, blank=True)
    target_id = models.PositiveBigIntegerField(null=True, blank=True)
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
