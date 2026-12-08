from django.contrib.auth.backends import ModelBackend

from .models import User


class EmailBackend(ModelBackend):
    """Authenticate with email + password; suspended accounts cannot sign in."""

    def authenticate(self, request, email=None, password=None, username=None, **kwargs):
        email = (email or username or "").lower().strip()
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            User().set_password(password)  # equalise timing
            return None
        if user.check_password(password) and self.user_can_authenticate(user) and not user.is_suspended:
            return user
        return None
