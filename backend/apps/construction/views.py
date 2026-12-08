from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.communication.services import log_activity, notify
from apps.payments.models import Payment
from buildsense.money import inr
from buildsense.permissions import HasRole, IsActiveAccount, Role, is_admin

from .models import ConstructionRequest, Design, Expense, Project, Quotation
from .serializers import (
    ConstructionRequestSerializer,
    DesignSerializer,
    ExpenseSerializer,
    ProgressUpdateSerializer,
    ProjectSerializer,
    QuotationSerializer,
    verified_providers,
)

User = get_user_model()
MAX_UPLOAD = 8 * 1024 * 1024


def require(condition, message="You do not have permission to perform this action."):
    if not condition:
        raise PermissionDenied(message)


def require_state(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


class RoleViewSetMixin:
    """`create_roles` may create; everything else needs an authenticated, active account."""

    create_roles = ()

    def get_permissions(self):
        if self.action == "create" and self.create_roles:
            return [HasRole.of(*self.create_roles)(), IsActiveAccount()]
        return [permissions.IsAuthenticated(), IsActiveAccount()]


class ConstructionRequestViewSet(RoleViewSetMixin, viewsets.ModelViewSet):
    serializer_class = ConstructionRequestSerializer
    create_roles = (Role.BUYER,)
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["status", "city", "architect_status"]
    search_fields = ["title", "requirements", "city"]
    ordering_fields = ["created_at", "budget_max"]

    def get_queryset(self):
        user = self.request.user
        qs = ConstructionRequest.objects.select_related("buyer", "architect", "plot", "project").prefetch_related(
            "companies", "quotations")
        if is_admin(user):
            return qs
        if user.role == Role.BUYER:
            return qs.filter(buyer=user)
        if user.role == Role.ARCHITECT:
            return qs.filter(architect=user)
        if user.role == Role.CONSTRUCTION:
            return qs.filter(companies=user)
        return qs.none()

    def _link(self, req):
        return f"/app/requests/{req.pk}"

    def _invite_architect(self, req):
        notify([req.architect], "Design invitation", f"{req.buyer.display_name} invited you to design “{req.title}”.",
               kind="request", link=self._link(req))

    def _notify_companies(self, req, companies):
        notify(companies, "New construction request", f"{req.buyer.display_name} sent you “{req.title}” in {req.city}.",
               kind="request", link=self._link(req))

    def perform_create(self, serializer):
        require(self.request.user.role == Role.BUYER, "Only buyers can raise construction requests.")
        architect = serializer.validated_data.get("architect")
        req = serializer.save(
            buyer=self.request.user,
            architect_status=ConstructionRequest.ArchitectStatus.INVITED if architect
            else ConstructionRequest.ArchitectStatus.NONE,
        )
        if req.architect:
            self._invite_architect(req)
        self._notify_companies(req, req.companies.all())
        if req.plot:
            notify([req.plot.seller, req.plot.broker], "Your plot is part of a construction plan",
                   f"{req.buyer.display_name} linked {req.plot.title} to a build request.", kind="request",
                   link=f"/app/listings/{req.plot.pk}")
        log_activity(req.buyer, "request.created", req, f"{req.buyer.display_name} raised “{req.title}”")

    def perform_update(self, serializer):
        req = serializer.instance
        require(self.request.user == req.buyer or is_admin(self.request.user), "Only the buyer can edit this request.")
        require_state(not req.is_closed, "This request is closed.")
        # Provider assignment has dedicated actions so that invitations are tracked.
        serializer.validated_data.pop("architect", None)
        serializer.validated_data.pop("companies", None)
        serializer.save()

    def _owned_open_request(self):
        req = self.get_object()
        require(self.request.user == req.buyer or is_admin(self.request.user), "Only the buyer can do this.")
        require_state(not req.is_closed, "This request is closed.")
        return req

    @action(detail=True, methods=["post"])
    def invite_architect(self, request, pk=None):
        req = self._owned_open_request()
        architect = verified_providers(Role.ARCHITECT).filter(pk=request.data.get("architect_id") or 0).first()
        require_state(architect, "Choose a verified architect.")
        require_state(
            not (req.architect_id == architect.pk and req.architect_status != ConstructionRequest.ArchitectStatus.DECLINED),
            "This architect is already invited.")
        req.architect = architect
        req.architect_status = ConstructionRequest.ArchitectStatus.INVITED
        req.save()
        self._invite_architect(req)
        return Response(self.get_serializer(req).data)

    @action(detail=True, methods=["post"])
    def invite_companies(self, request, pk=None):
        req = self._owned_open_request()
        ids = request.data.get("company_ids") or []
        require_state(isinstance(ids, list) and ids, "Choose at least one construction company.")
        existing = set(req.companies.values_list("pk", flat=True))
        companies = list(verified_providers(Role.CONSTRUCTION).filter(pk__in=ids).exclude(pk__in=existing))
        require_state(companies, "Those companies were already invited or are not verified.")
        req.companies.add(*companies)
        self._notify_companies(req, companies)
        return Response(self.get_serializer(self.get_queryset().get(pk=req.pk)).data)

    @action(detail=True, methods=["post"])
    def respond_architect(self, request, pk=None):
        req = self.get_object()
        require(request.user.pk == req.architect_id, "Only the invited architect can respond.")
        require_state(req.architect_status == ConstructionRequest.ArchitectStatus.INVITED, "Nothing to respond to.")
        accept = str(request.data.get("accept", "")).lower() in ("true", "1", "yes")
        if accept:
            req.architect_status = ConstructionRequest.ArchitectStatus.ACCEPTED
            if req.status == ConstructionRequest.Status.OPEN:
                req.status = ConstructionRequest.Status.IN_DESIGN
        else:
            req.architect_status = ConstructionRequest.ArchitectStatus.DECLINED
        req.save()
        notify([req.buyer], "Architect accepted" if accept else "Architect declined",
               f"{request.user.display_name} {'accepted' if accept else 'declined'} “{req.title}”.", kind="request",
               link=self._link(req))
        data = self.get_serializer(req).data
        if not accept:
            req.architect = None
            req.save(update_fields=["architect"])
        return Response(data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        req = self._owned_open_request()
        req.status = ConstructionRequest.Status.CANCELLED
        req.save()
        req.quotations.filter(status=Quotation.Status.SUBMITTED).update(
            status=Quotation.Status.REJECTED, response_note="Request cancelled by buyer.")
        notify([req.architect, *req.companies.all()], "Request cancelled", f"“{req.title}” was cancelled.",
               kind="request", link=self._link(req))
        log_activity(request.user, "request.cancelled", req, f"“{req.title}” cancelled")
        return Response(self.get_serializer(req).data)


class DesignViewSet(RoleViewSetMixin, viewsets.ModelViewSet):
    serializer_class = DesignSerializer
    create_roles = (Role.ARCHITECT,)
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["request", "status"]

    def get_queryset(self):
        user = self.request.user
        qs = Design.objects.select_related("request", "architect").prefetch_related("materials")
        if is_admin(user):
            return qs
        if user.role == Role.BUYER:
            return qs.filter(request__buyer=user)
        if user.role == Role.ARCHITECT:
            return qs.filter(architect=user)
        if user.role == Role.CONSTRUCTION:
            # Companies work from the approved design of requests sent to them.
            return qs.filter(request__companies=user, status=Design.Status.APPROVED)
        return qs.none()

    def perform_create(self, serializer):
        require(self.request.user.role == Role.ARCHITECT, "Only architects can submit designs.")
        design = serializer.save(architect=self.request.user)
        req = design.request
        if req.status in (ConstructionRequest.Status.OPEN, ConstructionRequest.Status.DESIGN_APPROVED):
            req.status = ConstructionRequest.Status.IN_DESIGN
            req.save(update_fields=["status", "updated_at"])
        notify([req.buyer], "New design submitted",
               f"{design.architect.display_name} submitted version {design.version} for “{req.title}”.", kind="design",
               link=f"/app/requests/{req.pk}")
        log_activity(design.architect, "design.submitted", design, f"Design v{design.version} for “{req.title}”")

    def perform_update(self, serializer):
        design = serializer.instance
        require(self.request.user == design.architect, "Only the architect can edit this design.")
        require_state(design.status in (Design.Status.SUBMITTED, Design.Status.REVISION_REQUESTED),
                      "Approved designs are locked. Submit a new version instead.")
        serializer.save()

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def upload(self, request, pk=None):
        design = self.get_object()
        require(request.user == design.architect, "Only the architect can upload the floor plan.")
        require_state(design.status != Design.Status.SUPERSEDED, "This version has been replaced.")
        f = request.FILES.get("floor_plan")
        require_state(f, "Attach a floor plan file.")
        require_state(f.name.lower().endswith((".pdf", ".png", ".jpg", ".jpeg", ".webp", ".dwg")),
                      "Upload a PDF, image or DWG file.")
        require_state(f.size <= MAX_UPLOAD, "File must be under 8 MB.")
        design.floor_plan = f
        design.save(update_fields=["floor_plan", "updated_at"])
        return Response(self.get_serializer(design).data)

    def _buyer_review(self):
        design = self.get_object()
        require(self.request.user == design.request.buyer, "Only the buyer can review this design.")
        require_state(design.status == Design.Status.SUBMITTED, "This design is not awaiting review.")
        require_state(not design.request.is_closed, "This request is closed.")
        return design

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def approve(self, request, pk=None):
        design = self._buyer_review()
        req = design.request
        req.designs.filter(status=Design.Status.APPROVED).update(status=Design.Status.SUPERSEDED)
        design.status = Design.Status.APPROVED
        design.buyer_feedback = request.data.get("feedback", "")
        design.save()
        has_quotes = req.quotations.filter(status=Quotation.Status.SUBMITTED).exists()
        req.status = ConstructionRequest.Status.QUOTED if has_quotes else ConstructionRequest.Status.DESIGN_APPROVED
        req.save(update_fields=["status", "updated_at"])

        if design.design_fee > 0:
            billed = design.request.designs.filter(payments__status__in=[
                Payment.Status.REQUESTED, Payment.Status.PAID, Payment.Status.CONFIRMED]).exists()
            if not billed:
                Payment.objects.create(
                    design=design, payer=req.buyer, payee=design.architect, amount=design.design_fee,
                    purpose=Payment.Purpose.DESIGN_FEE, title=f"Design fee — {req.title}",
                    due_date=timezone.localdate() + timedelta(days=7), created_by=design.architect)
        notify([design.architect], "Design approved", f"Your design for “{req.title}” was approved.", kind="design",
               link=f"/app/requests/{req.pk}")
        notify(req.companies.all(), "Approved design available", f"“{req.title}” has an approved design to quote on.",
               kind="design", link=f"/app/requests/{req.pk}")
        log_activity(request.user, "design.approved", design, f"Design approved for “{req.title}”")
        return Response(self.get_serializer(design).data)

    @action(detail=True, methods=["post"])
    def request_revision(self, request, pk=None):
        design = self._buyer_review()
        feedback = (request.data.get("feedback") or "").strip()
        require_state(feedback, "Tell the architect what to change.")
        design.status = Design.Status.REVISION_REQUESTED
        design.buyer_feedback = feedback
        design.save()
        notify([design.architect], "Revision requested", feedback[:200], kind="design",
               link=f"/app/requests/{design.request_id}")
        return Response(self.get_serializer(design).data)


class QuotationViewSet(RoleViewSetMixin, viewsets.ModelViewSet):
    serializer_class = QuotationSerializer
    create_roles = (Role.CONSTRUCTION,)
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["request", "status"]
    ordering_fields = ["total_amount", "duration_weeks", "created_at"]

    def get_queryset(self):
        user = self.request.user
        qs = Quotation.objects.select_related("request", "company", "project")
        if is_admin(user):
            return qs
        if user.role == Role.BUYER:
            return qs.filter(request__buyer=user)
        if user.role == Role.CONSTRUCTION:
            return qs.filter(company=user)
        return qs.none()

    def perform_create(self, serializer):
        require(self.request.user.role == Role.CONSTRUCTION, "Only construction companies can quote.")
        quote = serializer.save(company=self.request.user)
        req = quote.request
        if req.status in (ConstructionRequest.Status.OPEN, ConstructionRequest.Status.DESIGN_APPROVED):
            req.status = ConstructionRequest.Status.QUOTED
            req.save(update_fields=["status", "updated_at"])
        notify([req.buyer], "New quotation received",
               f"{quote.company.display_name} quoted {inr(quote.total_amount)} for “{req.title}”.", kind="quotation",
               link=f"/app/requests/{req.pk}", email=True)
        log_activity(quote.company, "quotation.submitted", quote, f"Quotation for “{req.title}”")

    def perform_update(self, serializer):
        quote = serializer.instance
        require(self.request.user == quote.company, "Only the company can edit its quotation.")
        require_state(quote.status == Quotation.Status.SUBMITTED, "Only open quotations can be edited.")
        quote = serializer.save()
        notify([quote.request.buyer], "Quotation updated",
               f"{quote.company.display_name} updated their quotation to {inr(quote.total_amount)}.", kind="quotation",
               link=f"/app/requests/{quote.request_id}")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def accept(self, request, pk=None):
        quote = self.get_object()
        require(request.user == quote.request.buyer, "Only the buyer can accept a quotation.")
        req = ConstructionRequest.objects.select_for_update().get(pk=quote.request_id)
        quote.refresh_from_db()
        require_state(not req.is_closed, "This request is closed.")
        require_state(quote.status == Quotation.Status.SUBMITTED, "This quotation is no longer open.")
        require_state(not quote.valid_until or quote.valid_until >= timezone.localdate(), "This quotation has expired.")
        require_state(not quote.company.is_suspended, "This company is currently suspended.")

        quote.status = Quotation.Status.ACCEPTED
        quote.save()
        others = list(req.quotations.filter(status=Quotation.Status.SUBMITTED).select_related("company"))
        req.quotations.filter(pk__in=[o.pk for o in others]).update(
            status=Quotation.Status.REJECTED, response_note="Another quotation was accepted.")

        start = quote.proposed_start_date or req.preferred_start_date
        approved = req.designs.filter(status=Design.Status.APPROVED).first()
        project = Project.objects.create(
            request=req, quotation=quote, buyer=req.buyer, company=quote.company,
            architect=req.architect if (approved or req.architect_status == "accepted") else None,
            name=req.title, address=req.address, city=req.city, budget=quote.total_amount, start_date=start,
            expected_end_date=start + timedelta(weeks=quote.duration_weeks) if start else None,
        )
        req.status = ConstructionRequest.Status.CONTRACTED
        req.save(update_fields=["status", "updated_at"])

        link = f"/app/projects/{project.pk}"
        notify([quote.company], "Quotation accepted!", f"{req.buyer.display_name} accepted your quotation for “{req.title}”.",
               kind="quotation", link=link, email=True)
        notify([o.company for o in others], "Quotation not selected", f"Another company was chosen for “{req.title}”.",
               kind="quotation", link="/app/quotations")
        notify([project.architect], "Construction project started", f"“{project.name}” moved to construction.",
               kind="project", link=link)
        log_activity(request.user, "project.created", project, f"Project “{project.name}” created")
        return Response(self.get_serializer(self.get_queryset().get(pk=quote.pk)).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        quote = self.get_object()
        require(request.user == quote.request.buyer, "Only the buyer can reject a quotation.")
        require_state(quote.status == Quotation.Status.SUBMITTED, "This quotation is no longer open.")
        quote.status = Quotation.Status.REJECTED
        quote.response_note = request.data.get("note", "")[:255]
        quote.save()
        notify([quote.company], "Quotation declined", f"Your quotation for “{quote.request.title}” was declined.",
               kind="quotation", link="/app/quotations")
        return Response(self.get_serializer(quote).data)

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        quote = self.get_object()
        require(request.user == quote.company, "Only the company can withdraw its quotation.")
        require_state(quote.status == Quotation.Status.SUBMITTED, "This quotation is no longer open.")
        quote.status = Quotation.Status.WITHDRAWN
        quote.save()
        notify([quote.request.buyer], "Quotation withdrawn", f"{quote.company.display_name} withdrew their quotation.",
               kind="quotation", link=f"/app/requests/{quote.request_id}")
        return Response(self.get_serializer(quote).data)


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    permission_classes = [permissions.IsAuthenticated, IsActiveAccount]
    filterset_fields = ["status", "stage"]
    search_fields = ["name", "city"]
    ordering_fields = ["created_at", "progress_percent", "expected_end_date"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    TRANSITIONS = {
        Project.Status.PLANNING: {Project.Status.IN_PROGRESS, Project.Status.ON_HOLD, Project.Status.CANCELLED},
        Project.Status.IN_PROGRESS: {Project.Status.ON_HOLD, Project.Status.COMPLETED, Project.Status.CANCELLED},
        Project.Status.ON_HOLD: {Project.Status.IN_PROGRESS, Project.Status.CANCELLED},
        Project.Status.COMPLETED: set(),
        Project.Status.CANCELLED: set(),
    }

    def get_queryset(self):
        user = self.request.user
        qs = Project.objects.select_related("buyer", "company", "architect")
        if is_admin(user):
            return qs
        return qs.filter(Q(buyer=user) | Q(company=user) | Q(architect=user))

    def create(self, request, *args, **kwargs):
        raise PermissionDenied("Projects are created when a buyer accepts a quotation.")

    def perform_update(self, serializer):
        project = serializer.instance
        user = self.request.user
        require(user == project.company or is_admin(user), "Only the construction company can update the project.")
        data = serializer.validated_data
        if "budget" in self.request.data:
            raise ValidationError({"budget": "The contract value is fixed by the accepted quotation."})
        data.pop("budget", None)
        old_status = project.status
        new_status = data.get("status", old_status)
        if new_status != old_status:
            require_state(new_status in self.TRANSITIONS[old_status],
                          f"A {project.get_status_display().lower()} project cannot move to that status.")
        extra = {}
        if new_status == Project.Status.COMPLETED and old_status != new_status:
            extra = {"progress_percent": 100, "stage": Project.Stage.HANDOVER, "actual_end_date": timezone.localdate()}
        project = serializer.save(**extra)
        if new_status != old_status:
            notify([project.buyer, project.architect], "Project status changed",
                   f"“{project.name}” is now {project.get_status_display().lower()}.", kind="project",
                   link=f"/app/projects/{project.pk}", email=True)
            log_activity(user, f"project.{new_status}", project, f"“{project.name}” → {project.get_status_display()}")

    @action(detail=True, methods=["get", "post"])
    def updates(self, request, pk=None):
        project = self.get_object()
        if request.method == "GET":
            qs = project.updates.select_related("author")
            return Response(ProgressUpdateSerializer(qs, many=True, context={"request": request}).data)

        user = request.user
        require(user.pk in (project.company_id, project.architect_id), "Only the company or architect can post updates.")
        require_state(project.status not in (Project.Status.COMPLETED, Project.Status.CANCELLED),
                      "This project is closed.")
        serializer = ProgressUpdateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        photo = serializer.validated_data.get("photo")
        require_state(not photo or photo.size <= MAX_UPLOAD, "Photo must be under 8 MB.")

        if user.pk == project.company_id:
            stage = serializer.validated_data.get("stage", project.stage)
            percent = serializer.validated_data.get("progress_percent", project.progress_percent)
            project.stage, project.progress_percent = stage, percent
            if project.status == Project.Status.PLANNING and percent > 0:
                project.status = Project.Status.IN_PROGRESS
            project.save()
            title = "Construction progress updated"
        else:  # architect: technical guidance only, never moves progress
            stage, percent = project.stage, project.progress_percent
            title = "Technical note from architect"
        update = serializer.save(project=project, author=user, stage=stage, progress_percent=percent)
        notify([u for u in (project.buyer, project.company, project.architect) if u and u != user], title,
               f"“{project.name}” — {percent}%: {update.note[:140]}", kind="project", link=f"/app/projects/{project.pk}")
        return Response(ProgressUpdateSerializer(update, context={"request": request}).data, status=201)


class ExpenseViewSet(RoleViewSetMixin, viewsets.ModelViewSet):
    """Internal cost records: visible to the owning construction company (and admins) only."""

    serializer_class = ExpenseSerializer
    create_roles = (Role.CONSTRUCTION,)
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filterset_fields = ["project", "category"]
    search_fields = ["description", "vendor"]
    ordering_fields = ["date", "amount"]

    def get_queryset(self):
        user = self.request.user
        qs = Expense.objects.select_related("project")
        if is_admin(user):
            return qs
        return qs.filter(project__company=user)

    def perform_create(self, serializer):
        require(self.request.user.role == Role.CONSTRUCTION, "Only construction companies record expenses.")
        serializer.save(recorded_by=self.request.user)

    def perform_update(self, serializer):
        require(self.request.user == serializer.instance.project.company)
        serializer.save()

    def perform_destroy(self, instance):
        require(self.request.user == instance.project.company or is_admin(self.request.user))
        instance.delete()

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.filter_queryset(self.get_queryset())
        by_category = list(qs.values("category").annotate(total=Sum("amount")).order_by("-total"))
        labels = dict(Expense.Category.choices)
        return Response({
            "total": str(qs.aggregate(s=Sum("amount"))["s"] or 0),
            "by_category": [{"category": r["category"], "label": labels.get(r["category"], r["category"]),
                             "total": str(r["total"])} for r in by_category],
        })

