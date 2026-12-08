from django.contrib import admin

from .models import Commission, Enquiry, Offer, Property, PropertyImage, Referral, SavedProperty, SiteVisit


class PropertyImageInline(admin.TabularInline):
    model = PropertyImage
    extra = 0


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("title", "city", "property_type", "price", "status", "seller", "broker", "is_featured", "created_at")
    list_filter = ("status", "property_type", "city", "is_featured")
    search_fields = ("title", "city", "locality", "seller__email", "broker__email")
    inlines = [PropertyImageInline]
    actions = ["approve"]

    @admin.action(description="Approve selected listings")
    def approve(self, request, queryset):
        queryset.update(status=Property.Status.APPROVED, reviewed_by=request.user)


for model, cols in (
    (Enquiry, ("property", "buyer", "assigned_to", "status", "created_at")),
    (SiteVisit, ("property", "buyer", "host", "scheduled_at", "status")),
    (Offer, ("property", "buyer", "amount", "status", "created_at")),
    (Commission, ("broker", "property", "amount", "status", "created_at")),
    (SavedProperty, ("user", "property", "created_at")),
    (Referral, ("broker", "buyer", "property", "provider", "created_at")),
):
    admin.site.register(model, type(f"{model.__name__}Admin", (admin.ModelAdmin,), {"list_display": cols,
                        "list_filter": ("status",) if hasattr(model, "status") else ()}))
