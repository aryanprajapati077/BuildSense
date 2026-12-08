from django.contrib.auth.models import update_last_login
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.communication.services import log_activity, notify
from buildsense.permissions import IsAdminRole, Role

from .models import User
from .serializers import (
    AdminUserSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    MeSerializer,
    RegisterSerializer,
    UserPublicSerializer,
)


def auth_payload(user):
    token, _ = Token.objects.get_or_create(user=user)
    return {"token": token.key, "user": MeSerializer(user).data}


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_activity(user, "user.registered", user, f"{user.display_name} registered as {user.get_role_display()}")
        if user.role in Role.PROVIDERS:
            notify(
                User.objects.admins_with("users"),
                "New professional awaiting verification",
                f"{user.display_name} registered as {user.get_role_display()}.",
                kind="verification",
                link="/app/admin/users",
            )
        return Response(auth_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        update_last_login(None, user)
        return Response(auth_payload(user))


class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.must_change_password = False
        request.user.save(update_fields=["password", "must_change_password"])
        Token.objects.filter(user=request.user).delete()
        return Response(auth_payload(request.user))


class DirectoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Public directory of verified professionals (brokers, architects, construction companies)
    plus a lookup of sellers for brokers who list on a seller's behalf.
    """

    serializer_class = UserPublicSerializer
    search_fields = ["first_name", "last_name", "company_name", "city", "specialization"]
    ordering_fields = ["years_experience", "date_joined", "first_name"]
    filterset_fields = ["role", "city"]

    def get_permissions(self):
        return [permissions.AllowAny()]

    def get_queryset(self):
        user = self.request.user
        roles = list(Role.PROVIDERS)
        # Brokers need to pick the seller they are listing for (broker <-> seller are connected).
        if user.is_authenticated and user.role in (Role.BROKER, Role.ADMIN):
            roles.append(Role.SELLER)
        qs = User.objects.filter(role__in=roles, is_active=True, is_suspended=False)
        if not (user.is_authenticated and user.role in (Role.BROKER, Role.ADMIN)):
            qs = qs.filter(is_verified=True)
        else:
            qs = qs.filter(Q(is_verified=True) | Q(role=Role.SELLER))
        return qs.order_by("-is_verified", "-years_experience", "id")


class AdminUserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminRole]
    queryset = User.objects.all()
    filterset_fields = ["role", "is_verified", "verification_status", "is_suspended"]
    search_fields = ["email", "first_name", "last_name", "company_name", "city"]
    ordering_fields = ["date_joined", "last_login", "email"]

    def get_object(self):
        user = super().get_object()
        # Admin accounts are managed on the Team page; only super admins may touch them.
        is_admin_account = user.role == Role.ADMIN or user.is_superuser
        if self.request.method not in SAFE_METHODS and is_admin_account and not self.request.user.has_full_access:
            raise PermissionDenied("Only a super admin can change an admin account.")
        return user

    def _set_verification(self, request, approve):
        user = self.get_object()
        note = request.data.get("note", "")
        user.is_verified = approve
        user.verification_status = User.VerificationStatus.VERIFIED if approve else User.VerificationStatus.REJECTED
        user.verification_note = note
        user.verified_at = timezone.now() if approve else None
        user.save()
        verb = "verified" if approve else "rejected"
        log_activity(request.user, f"user.{verb}", user, f"{user.display_name} {verb}")
        notify(
            [user],
            "Account verified" if approve else "Verification declined",
            "Your BuildSense account is verified." if approve else f"Verification declined. {note}".strip(),
            kind="verification",
            link="/app/profile",
        )
        return Response(self.get_serializer(user).data)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        return self._set_verification(request, True)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._set_verification(request, False)

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        user = self.get_object()
        if user.pk == request.user.pk:
            return Response({"detail": "You cannot suspend your own account."}, status=400)
        user.is_suspended = not user.is_suspended
        user.save(update_fields=["is_suspended"])
        if user.is_suspended:
            Token.objects.filter(user=user).delete()
        verb = "suspended" if user.is_suspended else "reactivated"
        log_activity(request.user, f"user.{verb}", user, f"{user.display_name} {verb}")
        return Response(self.get_serializer(user).data)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        by_role = dict(User.objects.values_list("role").annotate(n=Count("id")))
        pending = User.objects.filter(role__in=Role.PROVIDERS, verification_status=User.VerificationStatus.PENDING).count()
        return Response({"by_role": by_role, "pending_verification": pending, "total": sum(by_role.values())})
