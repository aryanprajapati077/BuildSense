from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from buildsense.permissions import Role


class BuildSenseUserManager(UserManager):
    """Users sign in with their email address; username mirrors it."""

    def _prepare(self, email, extra_fields):
        email = self.normalize_email(email).lower()
        extra_fields.setdefault("username", email)
        return email, extra_fields

    def create_user(self, email=None, password=None, **extra_fields):
        email, extra_fields = self._prepare(email, extra_fields)
        username = extra_fields.pop("username")
        return super().create_user(username, email, password, **extra_fields)

    def admins_with(self, page):
        """Active admins who can open `page` (used to address notifications)."""
        ids = [u.pk for u in self.filter(models.Q(role=Role.ADMIN) | models.Q(is_superuser=True), is_active=True)
               if u.can_open(page)]
        return self.filter(pk__in=ids)

    def create_superuser(self, email=None, password=None, **extra_fields):
        email, extra_fields = self._prepare(email, extra_fields)
        username = extra_fields.pop("username")
        extra_fields.setdefault("role", Role.ADMIN)
        extra_fields.setdefault("is_verified", True)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending review"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.CHOICES, default=Role.BUYER, db_index=True)
    phone = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=100, blank=True, db_index=True)
    state = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)

    # Professional profile (brokers, architects, construction companies)
    company_name = models.CharField(max_length=200, blank=True)
    license_number = models.CharField(max_length=100, blank=True)
    years_experience = models.PositiveSmallIntegerField(default=0)
    specialization = models.CharField(max_length=200, blank=True)
    website = models.URLField(blank=True)

    # Admin controls
    is_verified = models.BooleanField(default=False, db_index=True)
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    verification_note = models.CharField(max_length=255, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    is_suspended = models.BooleanField(default=False)

    # Admin team access (only meaningful when role is admin)
    is_super_admin = models.BooleanField(default=False)
    admin_pages = models.JSONField(default=list, blank=True)
    must_change_password = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    objects = BuildSenseUserManager()

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.display_name} ({self.get_role_display()})"

    @property
    def has_full_access(self):
        return self.is_superuser or (self.role == Role.ADMIN and self.is_super_admin)

    def can_open(self, page):
        return self.has_full_access or (self.role == Role.ADMIN and page in self.admin_pages)

    @property
    def granted_pages(self):
        from buildsense.admin_access import PAGE_KEYS

        return [key for key in PAGE_KEYS if self.can_open(key)]

    @property
    def display_name(self):
        if self.role in (Role.CONSTRUCTION,) and self.company_name:
            return self.company_name
        full = self.get_full_name().strip()
        return full or self.email

    def save(self, *args, **kwargs):
        self.email = (self.email or "").lower()
        if not self.username:
            self.username = self.email
        if self.role == Role.ADMIN:
            self.is_staff = True
        super().save(*args, **kwargs)
