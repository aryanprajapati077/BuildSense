from django.contrib import admin

from .models import ConstructionRequest, Design, Expense, MaterialEstimate, ProgressUpdate, Project, Quotation


@admin.register(ConstructionRequest)
class ConstructionRequestAdmin(admin.ModelAdmin):
    list_display = ("title", "buyer", "city", "status", "architect", "created_at")
    list_filter = ("status", "city")
    search_fields = ("title", "buyer__email")


class MaterialInline(admin.TabularInline):
    model = MaterialEstimate
    extra = 0


@admin.register(Design)
class DesignAdmin(admin.ModelAdmin):
    list_display = ("title", "request", "architect", "version", "status")
    list_filter = ("status",)
    inlines = [MaterialInline]


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = ("request", "company", "total_amount", "status", "created_at")
    list_filter = ("status",)


class UpdateInline(admin.TabularInline):
    model = ProgressUpdate
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "buyer", "company", "budget", "status", "progress_percent")
    list_filter = ("status", "stage")
    inlines = [UpdateInline]


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("project", "category", "description", "amount", "date")
    list_filter = ("category",)
