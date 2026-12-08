from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import UserContactSerializer, UserPublicSerializer
from apps.properties.models import Property
from buildsense.permissions import Role, is_admin

from .models import ConstructionRequest, Design, Expense, MaterialEstimate, ProgressUpdate, Project, Quotation

User = get_user_model()


def verified_providers(role):
    return User.objects.filter(role=role, is_verified=True, is_active=True, is_suspended=False)


class MaterialSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = MaterialEstimate
        fields = ["id", "category", "category_display", "item", "quantity", "unit", "unit_rate", "amount"]


class DesignSerializer(serializers.ModelSerializer):
    architect = UserContactSerializer(read_only=True)
    materials = MaterialSerializer(many=True, required=False)
    estimated_material_cost = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    request_title = serializers.CharField(source="request.title", read_only=True)
    floor_plan = serializers.SerializerMethodField()

    class Meta:
        model = Design
        fields = [
            "id", "request", "request_title", "architect", "version", "title", "description", "built_up_area_sqft",
            "floors", "room_layout", "technical_notes", "floor_plan", "attachment_url", "design_fee", "status",
            "status_display", "buyer_feedback", "materials", "estimated_material_cost", "created_at", "updated_at",
        ]
        read_only_fields = ["version", "status", "buyer_feedback", "created_at", "updated_at"]
        validators = []  # version is assigned server-side, so skip the (request, version) validator

    def get_floor_plan(self, obj):
        if not obj.floor_plan:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.floor_plan.url) if request else obj.floor_plan.url

    def validate_request(self, req):
        user = self.context["request"].user
        if req.architect_id != user.pk or req.architect_status != ConstructionRequest.ArchitectStatus.ACCEPTED:
            raise serializers.ValidationError("Accept the design invitation before submitting a design.")
        if req.is_closed:
            raise serializers.ValidationError("This request is closed.")
        return req

    @transaction.atomic
    def create(self, validated_data):
        materials = validated_data.pop("materials", [])
        req = ConstructionRequest.objects.select_for_update().get(pk=validated_data["request"].pk)
        latest = req.designs.aggregate(v=Max("version"))["v"] or 0
        req.designs.filter(status__in=[Design.Status.SUBMITTED, Design.Status.REVISION_REQUESTED]).update(
            status=Design.Status.SUPERSEDED)
        design = Design.objects.create(version=latest + 1, **validated_data)
        MaterialEstimate.objects.bulk_create([MaterialEstimate(design=design, **m) for m in materials])
        return design

    @transaction.atomic
    def update(self, instance, validated_data):
        materials = validated_data.pop("materials", None)
        validated_data.pop("request", None)
        instance = super().update(instance, validated_data)
        if materials is not None:
            instance.materials.all().delete()
            MaterialEstimate.objects.bulk_create([MaterialEstimate(design=instance, **m) for m in materials])
        return instance


class QuotationSerializer(serializers.ModelSerializer):
    company = UserContactSerializer(read_only=True)
    request_title = serializers.CharField(source="request.title", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    project_id = serializers.SerializerMethodField()

    class Meta:
        model = Quotation
        fields = [
            "id", "request", "request_title", "company", "design", "material_cost", "labour_cost", "other_cost",
            "total_amount", "duration_weeks", "proposed_start_date", "valid_until", "scope", "payment_terms",
            "status", "status_display", "response_note", "project_id", "created_at",
        ]
        read_only_fields = ["total_amount", "status", "response_note", "created_at"]

    def get_project_id(self, obj):
        project = getattr(obj, "project", None)
        return project.pk if project else None

    def validate_request(self, req):
        user = self.context["request"].user
        if not req.companies.filter(pk=user.pk).exists():
            raise serializers.ValidationError("This request was not sent to your company.")
        if req.is_closed:
            raise serializers.ValidationError("This request is closed for quotations.")
        return req

    def validate_valid_until(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError("Validity date cannot be in the past.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        req = attrs.get("request") or self.instance.request
        if self.instance and "request" in attrs and attrs["request"] != self.instance.request:
            raise serializers.ValidationError({"request": "A quotation cannot be moved to another request."})
        design = attrs.get("design")
        if design and (design.request_id != req.pk or design.status != Design.Status.APPROVED):
            raise serializers.ValidationError({"design": "Quote against the approved design of this request."})
        if self.instance is None and Quotation.objects.filter(
                request=req, company=user, status=Quotation.Status.SUBMITTED).exists():
            raise serializers.ValidationError("You already have an open quotation for this request.")
        total = sum(
            attrs.get(f, getattr(self.instance, f, 0) if self.instance else 0) or 0
            for f in ("material_cost", "labour_cost", "other_cost")
        )
        if total <= 0:
            raise serializers.ValidationError("The quotation total must be greater than zero.")
        return attrs


class ConstructionRequestSerializer(serializers.ModelSerializer):
    buyer = UserContactSerializer(read_only=True)
    architect = UserContactSerializer(read_only=True)
    companies = serializers.SerializerMethodField()
    architect_id = serializers.PrimaryKeyRelatedField(
        queryset=verified_providers(Role.ARCHITECT), write_only=True, required=False, allow_null=True, source="architect")
    company_ids = serializers.PrimaryKeyRelatedField(
        queryset=verified_providers(Role.CONSTRUCTION), write_only=True, required=False, many=True, source="companies")
    plot_title = serializers.CharField(source="plot.title", read_only=True, default=None)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    architect_status_display = serializers.CharField(source="get_architect_status_display", read_only=True)
    style_display = serializers.CharField(source="get_style_display", read_only=True)
    quotation_count = serializers.SerializerMethodField()
    project_id = serializers.SerializerMethodField()

    class Meta:
        model = ConstructionRequest
        fields = [
            "id", "buyer", "title", "requirements", "address", "city", "state", "plot_area_sqft", "built_up_area_sqft",
            "floors", "bedrooms", "bathrooms", "style", "style_display", "budget_min", "budget_max",
            "preferred_start_date", "needs_plot", "plot", "plot_title", "architect", "architect_id", "architect_status",
            "architect_status_display", "companies", "company_ids", "status", "status_display", "quotation_count",
            "project_id", "created_at", "updated_at",
        ]
        read_only_fields = ["architect_status", "status", "created_at", "updated_at"]

    def _viewer(self):
        return self.context["request"].user

    def get_companies(self, obj):
        user = self._viewer()
        companies = obj.companies.all()
        if user.role == Role.CONSTRUCTION and not is_admin(user):
            companies = [c for c in companies if c.pk == user.pk]  # competitors stay private
        return UserContactSerializer(companies, many=True, context=self.context).data

    def get_quotation_count(self, obj):
        user = self._viewer()
        if is_admin(user) or user.pk == obj.buyer_id:
            return len([q for q in obj.quotations.all() if q.status != Quotation.Status.WITHDRAWN])
        if user.role == Role.CONSTRUCTION:
            return len([q for q in obj.quotations.all() if q.company_id == user.pk])
        return None

    def get_project_id(self, obj):
        project = getattr(obj, "project", None)
        if project and (is_admin(self._viewer()) or project.is_member(self._viewer())):
            return project.pk
        return None

    def validate_plot(self, plot):
        if plot and (plot.property_type != Property.Type.PLOT or plot.status not in Property.PUBLIC_STATUSES):
            raise serializers.ValidationError("Choose a live plot / land listing.")
        return plot

    def validate(self, attrs):
        low = attrs.get("budget_min", getattr(self.instance, "budget_min", None))
        high = attrs.get("budget_max", getattr(self.instance, "budget_max", None))
        if low is not None and high is not None and low > high:
            raise serializers.ValidationError({"budget_max": "Maximum budget must be at least the minimum budget."})
        return attrs


class ProgressUpdateSerializer(serializers.ModelSerializer):
    author = UserPublicSerializer(read_only=True)
    stage_display = serializers.CharField(source="get_stage_display", read_only=True)

    class Meta:
        model = ProgressUpdate
        fields = ["id", "author", "stage", "stage_display", "progress_percent", "note", "photo", "created_at"]
        extra_kwargs = {"stage": {"required": False}, "progress_percent": {"required": False}}


class ProjectSerializer(serializers.ModelSerializer):
    buyer = UserContactSerializer(read_only=True)
    company = UserContactSerializer(read_only=True)
    architect = UserContactSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    stage_display = serializers.CharField(source="get_stage_display", read_only=True)
    budget = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()
    total_expenses = serializers.SerializerMethodField()
    remaining_budget = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id", "name", "address", "city", "buyer", "company", "architect", "request", "quotation", "budget",
            "total_expenses", "remaining_budget", "payments", "start_date", "expected_end_date", "actual_end_date",
            "status", "status_display", "stage", "stage_display", "progress_percent", "created_at", "updated_at",
        ]
        read_only_fields = ["request", "quotation", "actual_end_date", "stage", "progress_percent"]

    def _viewer(self):
        return self.context["request"].user

    def _sees_contract(self, obj):
        user = self._viewer()
        return is_admin(user) or user.pk in (obj.buyer_id, obj.company_id)

    def _sees_costs(self, obj):
        user = self._viewer()
        return is_admin(user) or user.pk == obj.company_id

    def get_budget(self, obj):
        return str(obj.budget) if self._sees_contract(obj) else None

    def get_payments(self, obj):
        return {k: str(v) for k, v in obj.payment_totals().items()} if self._sees_contract(obj) else None

    def get_total_expenses(self, obj):
        return str(obj.total_expenses) if self._sees_costs(obj) else None

    def get_remaining_budget(self, obj):
        return str(obj.budget - obj.total_expenses) if self._sees_costs(obj) else None


class ExpenseSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Expense
        fields = ["id", "project", "project_name", "category", "category_display", "description", "vendor", "amount",
                  "date", "receipt", "created_at"]

    def validate_project(self, project):
        if project.company_id != self.context["request"].user.pk:
            raise serializers.ValidationError("You can only record expenses on your own projects.")
        if project.status == Project.Status.CANCELLED:
            raise serializers.ValidationError("This project was cancelled.")
        return project

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Expense date cannot be in the future.")
        return value
