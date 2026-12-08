"""Role-based permission helpers shared by every app."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class Role:
    BUYER = "buyer"
    SELLER = "seller"
    BROKER = "broker"
    CONSTRUCTION = "construction"
    ARCHITECT = "architect"
    ADMIN = "admin"

    CHOICES = [
        (BUYER, "Buyer / Homeowner"),
        (SELLER, "Seller / Property Owner"),
        (BROKER, "Broker / Real Estate Agent"),
        (CONSTRUCTION, "Construction Company"),
        (ARCHITECT, "Architect / Engineer"),
        (ADMIN, "Admin"),
    ]
    SELF_REGISTER = [BUYER, SELLER, BROKER, CONSTRUCTION, ARCHITECT]
    PROVIDERS = [BROKER, CONSTRUCTION, ARCHITECT]


# Section 5 of the BuildSense spec: which roles may communicate directly.
CONNECTED_ROLES = {
    Role.BUYER: {Role.SELLER, Role.BROKER, Role.ARCHITECT, Role.CONSTRUCTION, Role.ADMIN},
    Role.SELLER: {Role.BUYER, Role.BROKER, Role.ADMIN},
    Role.BROKER: {Role.BUYER, Role.SELLER, Role.ADMIN},
    Role.ARCHITECT: {Role.BUYER, Role.CONSTRUCTION, Role.ADMIN},
    Role.CONSTRUCTION: {Role.BUYER, Role.ARCHITECT, Role.ADMIN},
    Role.ADMIN: {Role.BUYER, Role.SELLER, Role.BROKER, Role.ARCHITECT, Role.CONSTRUCTION, Role.ADMIN},
}


def can_communicate(user_a, user_b):
    if user_a.pk == user_b.pk:
        return False
    return user_b.role in CONNECTED_ROLES.get(user_a.role, set())


def is_admin(user):
    return bool(user and user.is_authenticated and (user.role == Role.ADMIN or user.is_superuser))


class IsAdminRole(BasePermission):
    message = "Administrator access is required."

    def has_permission(self, request, view):
        return is_admin(request.user)


class IsSuperAdmin(BasePermission):
    message = "Only a super admin can manage the team."

    def has_permission(self, request, view):
        return is_admin(request.user) and request.user.has_full_access


class HasRole(BasePermission):
    """Use as `HasRole.of("buyer", "seller")` in permission_classes."""

    roles = ()
    message = "Your role is not allowed to perform this action."

    @classmethod
    def of(cls, *roles):
        return type(f"HasRole_{'_'.join(roles)}", (cls,), {"roles": roles})

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.role in self.roles or is_admin(user)))


class IsActiveAccount(BasePermission):
    """Suspended accounts may read but not change anything."""

    message = "Your account is suspended. Please contact BuildSense support."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return not (user and user.is_authenticated and getattr(user, "is_suspended", False))
