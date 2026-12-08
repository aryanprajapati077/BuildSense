from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("title", "payer", "payee", "amount", "status", "purpose", "created_at")
    list_filter = ("status", "purpose")
    search_fields = ("title", "reference", "payer__email", "payee__email")
