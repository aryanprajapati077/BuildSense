from django.db.models import Max
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from buildsense.permissions import IsActiveAccount, IsAdminRole

from .models import ActivityLog, Message, Notification, Thread
from .serializers import ActivityLogSerializer, MessageSerializer, NotificationSerializer, ThreadSerializer
from .services import notify


class NotificationViewSet(mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    filterset_fields = ["is_read", "kind"]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=False, methods=["get"])
    def unread_count(self, request):
        return Response({"count": self.get_queryset().filter(is_read=False).count()})

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        updated = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({"updated": updated})


class ThreadViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ThreadSerializer
    permission_classes = [IsActiveAccount]
    search_fields = ["subject"]

    def get_queryset(self):
        return (
            Thread.objects.filter(participants=self.request.user)
            .prefetch_related("participants")
            .annotate(last_at=Max("messages__created_at"))
            .order_by("-updated_at")
        )

    def perform_create(self, serializer):
        sender = self.request.user
        recipient = serializer.validated_data.pop("recipient")
        body = serializer.validated_data.pop("body")
        thread = serializer.save(created_by=sender)
        thread.participants.add(sender, recipient)
        Message.objects.create(thread=thread, sender=sender, body=body)
        notify([recipient], f"New message from {sender.display_name}", thread.subject, kind="message",
               link=f"/app/messages/{thread.pk}")

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        thread = self.get_object()
        if request.method == "POST":
            if request.user.is_suspended:
                return Response({"detail": IsActiveAccount.message}, status=403)
            serializer = MessageSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            message = serializer.save(thread=thread, sender=request.user)
            thread.save(update_fields=["updated_at"])
            notify(thread.participants.exclude(pk=request.user.pk), f"New message from {request.user.display_name}",
                   message.body[:140], kind="message", link=f"/app/messages/{thread.pk}")
            return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)

        qs = thread.messages.select_related("sender")
        for msg in qs.exclude(sender=request.user).exclude(read_by=request.user):
            msg.read_by.add(request.user)
        return Response(MessageSerializer(qs, many=True).data)


class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAdminRole]
    queryset = ActivityLog.objects.select_related("actor")
    filterset_fields = ["action", "target_type"]
    search_fields = ["description", "action"]
