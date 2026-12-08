from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("email", "display_name", "role", "city", "is_verified", "is_suspended", "date_joined")
    list_filter = ("role", "is_verified", "verification_status", "is_suspended", "is_staff")
    search_fields = ("email", "first_name", "last_name", "company_name", "city")
    ordering = ("-date_joined",)
    fieldsets = BaseUserAdmin.fieldsets + (
        ("BuildSense profile", {"fields": (
            "role", "phone", "city", "state", "bio", "avatar", "company_name", "license_number",
            "years_experience", "specialization", "website",
        )}),
        ("Verification", {"fields": ("is_verified", "verification_status", "verification_note", "verified_at", "is_suspended")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (("BuildSense", {"fields": ("email", "role")}),)
