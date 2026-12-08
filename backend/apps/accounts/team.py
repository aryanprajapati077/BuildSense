"""Admin team: create admin logins and choose which pages each one may use."""

from django.contrib.auth import password_validation
from django.db import transaction
from rest_framework import mixins, serializers, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.communication.services import log_activity
from buildsense.admin_access import PAGE_KEYS, PAGES
from buildsense.permissions import IsSuperAdmin, Role

from .models import User


class TeamMemberSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(max_length=150, write_only=True, required=False)
    password = serializers.CharField(write_only=True, required=False, style={"input_type": "password"})
    level = serializers.ChoiceField(choices=["admin", "super"], write_only=True, required=False)
    pages = serializers.ListField(child=serializers.ChoiceField(choices=PAGE_KEYS), write_only=True, required=False)
    display_name = serializers.CharField(read_only=True)
    is_super_admin = serializers.BooleanField(source="has_full_access", read_only=True)
    admin_pages = serializers.ListField(source="granted_pages", read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "display_name", "is_super_admin", "admin_pages", "is_active", "must_change_password",
            "last_login", "full_name", "password", "level", "pages",
        ]
        read_only_fields = ["id", "is_active", "must_change_password", "last_login"]
        extra_kwargs = {"email": {"validators": []}}  # checked case-insensitively below

    def validate_email(self, value):
        if self.instance:
            raise serializers.ValidationError("The sign-in email cannot be changed.")
        value = value.lower().strip()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        if not self.instance:
            missing = {f: "This field is required." for f in ("full_name", "email", "password") if not attrs.get(f)}
            if missing:
                raise serializers.ValidationError(missing)
            validate_password(attrs["password"], User(email=attrs["email"], first_name=attrs["full_name"]))
        elif "password" in attrs:
            raise serializers.ValidationError({"password": "Use reset password instead."})
        level = attrs.get("level") or ("super" if self.instance and self.instance.has_full_access else "admin")
        pages = attrs.get("pages", self.instance.admin_pages if self.instance else [])
        if level == "admin" and not pages:
            raise serializers.ValidationError({"pages": "Choose at least one page."})
        attrs["level"], attrs["pages"] = level, pages
        return attrs

    def _apply(self, user, data):
        if "full_name" in data:
            user.first_name, _, user.last_name = data["full_name"].strip().partition(" ")
        user.is_super_admin = data["level"] == "super"
        user.admin_pages = [] if user.is_super_admin else [k for k in PAGE_KEYS if k in data["pages"]]

    def create(self, data):
        user = User(email=data["email"], role=Role.ADMIN, is_verified=True,
                    verification_status=User.VerificationStatus.VERIFIED, must_change_password=True)
        self._apply(user, data)
        user.set_password(data["password"])
        user.save()
        return user

    def update(self, user, data):
        self._apply(user, data)
        if data["level"] == "admin":
            user.is_superuser = False  # otherwise Django's flag would keep full access
        user.save()
        return user


def validate_password(password, user):
    try:
        password_validation.validate_password(password, user)
    except password_validation.ValidationError as error:
        raise serializers.ValidationError({"password": error.messages})


class TeamViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = TeamMemberSerializer
    permission_classes = [IsSuperAdmin]
    http_method_names = ["get", "post", "patch", "head", "options"]
    search_fields = ["email", "first_name", "last_name"]

    def get_queryset(self):
        return User.objects.filter(role=Role.ADMIN).order_by("-is_active", "date_joined", "id")

    def _other(self):
        """The target account; nobody may change their own access (prevents self lock-out)."""
        user = self.get_object()
        if user.pk == self.request.user.pk:
            raise serializers.ValidationError({"detail": "You cannot change your own access."})
        return user

    def _log(self, verb, user):
        log_activity(self.request.user, f"team.{verb}", user, f"Admin {user.display_name}: {verb.replace('_', ' ')}")

    def perform_create(self, serializer):
        self._log("created", serializer.save())

    @transaction.atomic
    def perform_update(self, serializer):
        self._other()
        self._log("permissions_changed", serializer.save())

    @action(detail=False, methods=["get"])
    def pages(self, request):
        return Response([{"key": key, "label": label} for key, label in PAGES])

    @action(detail=True, methods=["post"])
    def set_active(self, request, pk=None):
        user = self._other()
        user.is_active = bool(request.data.get("active"))
        user.save(update_fields=["is_active"])
        if not user.is_active:
            Token.objects.filter(user=user).delete()
        self._log("reactivated" if user.is_active else "deactivated", user)
        return Response(self.get_serializer(user).data)

    @action(detail=True, methods=["post"])
    def reset_password(self, request, pk=None):
        user = self._other()
        password = str(request.data.get("password", ""))
        validate_password(password, user)
        user.set_password(password)
        user.must_change_password = True
        user.save(update_fields=["password", "must_change_password"])
        Token.objects.filter(user=user).delete()
        self._log("password_reset", user)
        return Response(self.get_serializer(user).data)
