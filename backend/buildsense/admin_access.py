"""
Page-level access for admin team members.

Super admins can do everything. Other admins may only call the APIs behind the pages
they were granted. The check runs at authentication time so that every endpoint is
covered, including ones that are public to visitors, and unknown endpoints are refused.
"""

from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.exceptions import PermissionDenied

from buildsense.permissions import Role

PAGES = [
    ("overview", "Overview & analytics"),
    ("users", "Users & verification"),
    ("listings", "Listing review"),
    ("requests", "Construction requests"),
    ("projects", "Projects & expenses"),
    ("sales", "Sales, enquiries & visits"),
    ("payments", "Transactions"),
    ("commissions", "Commissions"),
    ("activity", "Activity log"),
    ("messages", "Messages"),
]
PAGE_KEYS = [key for key, _ in PAGES]

# Anything every signed-in admin needs: sign in/out, own profile, own notifications.
OPEN = ("auth/", "notifications/", "dashboard/", "directory/", "health/")

# API prefix -> page that grants it. "admin/team/" is deliberately absent (super admins only).
RESOURCES = {
    "admin/analytics/": "overview",
    "admin/users/": "users",
    "admin/activity/": "activity",
    "properties/": "listings",
    "construction-requests/": "requests",
    "designs/": "requests",
    "quotations/": "requests",
    "projects/": "projects",
    "expenses/": "projects",
    "enquiries/": "sales",
    "visits/": "sales",
    "offers/": "sales",
    "referrals/": "sales",
    "payments/": "payments",
    "commissions/": "commissions",
    "threads/": "messages",
}


def check(user, path):
    if user.role != Role.ADMIN and not user.is_superuser:
        return
    path = path.removeprefix("/api/")
    if user.must_change_password and not path.startswith("auth/"):
        raise PermissionDenied("Change your temporary password to continue.")
    if user.has_full_access or path.startswith(OPEN):
        return
    page = next((page for prefix, page in RESOURCES.items() if path.startswith(prefix)), None)
    if page is None or not user.can_open(page):
        raise PermissionDenied("You do not have access to this page. Ask a super admin to grant it.")


class _PageAccess:
    def authenticate(self, request):
        result = super().authenticate(request)
        if result:
            check(result[0], request.path_info)
        return result


class TokenAuth(_PageAccess, TokenAuthentication):
    pass


class SessionAuth(_PageAccess, SessionAuthentication):
    pass
