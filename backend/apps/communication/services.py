"""Helpers every app uses to keep the six roles in sync (spec section 6)."""

import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def notify(users, title, message="", kind="system", link="", email=False):
    """Create an in-app notification for each user (None entries are skipped)."""
    from .models import Notification

    recipients = {u.pk: u for u in users if u is not None}.values()
    Notification.objects.bulk_create(
        [Notification(user=u, title=title[:200], message=message, kind=kind, link=link) for u in recipients]
    )
    if email:
        for user in recipients:
            try:
                send_mail(title, message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
            except Exception:  # pragma: no cover - mail must never break a request
                logger.exception("Failed to send notification email")


def log_activity(actor, action, target=None, description=""):
    from .models import ActivityLog

    ActivityLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        action=action,
        target_type=target.__class__.__name__ if target is not None else "",
        target_id=getattr(target, "pk", None),
        description=(description or action)[:255],
    )
