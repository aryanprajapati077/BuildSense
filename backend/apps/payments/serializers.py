from rest_framework import serializers

from apps.accounts.serializers import UserContactSerializer

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    payer = UserContactSerializer(read_only=True)
    payee = UserContactSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    purpose_display = serializers.CharField(source="get_purpose_display", read_only=True)
    context_label = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id", "project", "offer", "design", "context_label", "payer", "payee", "title", "purpose",
            "purpose_display", "amount", "due_date", "status", "status_display", "method", "reference", "note",
            "paid_at", "confirmed_at", "created_at",
        ]
        read_only_fields = ["design", "purpose", "status", "paid_at", "confirmed_at", "created_at"]

    def get_context_label(self, obj):
        if obj.project_id:
            return obj.project.name
        if obj.offer_id:
            return obj.offer.property.title
        if obj.design_id:
            return obj.design.request.title
        return ""
