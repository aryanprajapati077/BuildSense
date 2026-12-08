from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.serializers import UserPublicSerializer
from buildsense.permissions import can_communicate

from .models import ActivityLog, Message, Notification, Thread

User = get_user_model()


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "title", "message", "link", "is_read", "created_at"]
        read_only_fields = ["id", "kind", "title", "message", "link", "created_at"]


class MessageSerializer(serializers.ModelSerializer):
    sender = UserPublicSerializer(read_only=True)

    class Meta:
        model = Message
        fields = ["id", "thread", "sender", "body", "created_at"]
        read_only_fields = ["id", "thread", "sender", "created_at"]


class ThreadSerializer(serializers.ModelSerializer):
    participants = UserPublicSerializer(many=True, read_only=True)
    recipient_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True), write_only=True, source="recipient"
    )
    body = serializers.CharField(write_only=True)
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Thread
        fields = [
            "id", "subject", "participants", "property", "construction_request", "project", "created_at",
            "updated_at", "recipient_id", "body", "last_message", "unread_count",
        ]
        read_only_fields = ["id", "participants", "construction_request", "project", "created_at", "updated_at"]

    def get_last_message(self, obj):
        msg = obj.messages.order_by("-created_at").select_related("sender").first()
        return MessageSerializer(msg).data if msg else None

    def get_unread_count(self, obj):
        user = self.context["request"].user
        return obj.messages.exclude(sender=user).exclude(read_by=user).count()

    def validate(self, attrs):
        sender = self.context["request"].user
        recipient = attrs["recipient"]
        if not can_communicate(sender, recipient):
            raise serializers.ValidationError(
                f"{sender.get_role_display()} accounts cannot message {recipient.get_role_display()} accounts directly."
            )
        return attrs


class ActivityLogSerializer(serializers.ModelSerializer):
    actor = UserPublicSerializer(read_only=True)

    class Meta:
        model = ActivityLog
        fields = ["id", "actor", "action", "target_type", "target_id", "description", "created_at"]
