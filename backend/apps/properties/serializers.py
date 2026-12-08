from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import UserContactSerializer, UserPublicSerializer
from apps.communication.models import Thread
from buildsense.permissions import Role

from .models import Commission, Enquiry, Offer, Property, PropertyImage, Referral, SiteVisit

User = get_user_model()


class PropertyImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PropertyImage
        fields = ["id", "image", "caption", "created_at"]


class PropertySerializer(serializers.ModelSerializer):
    seller = UserPublicSerializer(read_only=True)
    broker = UserPublicSerializer(read_only=True)
    seller_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=Role.SELLER), source="seller", write_only=True, required=False
    )
    broker_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=Role.BROKER, is_suspended=False),
        source="broker", write_only=True, required=False, allow_null=True,
    )
    images = PropertyImageSerializer(many=True, read_only=True)
    image = serializers.SerializerMethodField()
    type_display = serializers.CharField(source="get_property_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    price_per_sqft = serializers.SerializerMethodField()
    is_saved = serializers.SerializerMethodField()
    enquiry_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Property
        fields = [
            "id", "title", "description", "property_type", "type_display", "price", "area_sqft", "price_per_sqft",
            "bedrooms", "bathrooms", "floors", "year_built", "furnishing", "facing", "amenities", "address", "locality",
            "city", "state", "pincode", "cover_image", "cover_image_url", "image", "images", "commission_rate",
            "status", "status_display", "review_note", "is_featured", "views_count", "seller", "broker", "seller_id",
            "broker_id", "is_saved", "enquiry_count", "created_at", "updated_at",
        ]
        read_only_fields = ["status", "review_note", "is_featured", "views_count", "created_at", "updated_at"]
        extra_kwargs = {"cover_image": {"write_only": True, "required": False}}

    def get_image(self, obj):
        if obj.cover_image:
            request = self.context.get("request")
            return request.build_absolute_uri(obj.cover_image.url) if request else obj.cover_image.url
        return obj.cover_image_url or None

    def get_price_per_sqft(self, obj):
        return round(float(obj.price) / obj.area_sqft) if obj.area_sqft else None

    def get_is_saved(self, obj):
        user = self.context.get("request").user if self.context.get("request") else None
        if not user or not user.is_authenticated:
            return False
        saved_ids = self.context.get("saved_ids")
        if saved_ids is not None:
            return obj.pk in saved_ids
        return obj.saved_by.filter(user=user).exists()

    def validate_amenities(self, value):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise serializers.ValidationError("Amenities must be a list of strings.")
        return [v.strip()[:60] for v in value if v.strip()][:40]

    def validate(self, attrs):
        user = self.context["request"].user
        if self.instance is None and user.role == Role.BROKER and not attrs.get("seller"):
            raise serializers.ValidationError({"seller_id": "Choose the seller you are listing this property for."})
        return attrs


class EnquirySerializer(serializers.ModelSerializer):
    buyer = UserContactSerializer(read_only=True)
    assigned_to = UserContactSerializer(read_only=True)
    property_title = serializers.CharField(source="property.title", read_only=True)
    property_city = serializers.CharField(source="property.city", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Enquiry
        fields = [
            "id", "property", "property_title", "property_city", "buyer", "assigned_to", "message", "contact_phone",
            "status", "status_display", "response", "responded_at", "thread", "created_at", "updated_at",
        ]
        read_only_fields = ["buyer", "assigned_to", "status", "response", "responded_at", "thread"]

    def validate_property(self, prop):
        if prop.status != Property.Status.APPROVED:
            raise serializers.ValidationError("This property is not open for enquiries.")
        return prop


class SiteVisitSerializer(serializers.ModelSerializer):
    buyer = UserContactSerializer(read_only=True)
    host = UserContactSerializer(read_only=True)
    property_title = serializers.CharField(source="property.title", read_only=True)
    property_address = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = SiteVisit
        fields = [
            "id", "property", "property_title", "property_address", "buyer", "host", "enquiry", "scheduled_at",
            "status", "status_display", "buyer_note", "host_note", "feedback", "rating", "created_at",
        ]
        read_only_fields = ["buyer", "host", "status", "host_note", "feedback", "rating"]

    def get_property_address(self, obj):
        return f"{obj.property.address}, {obj.property.city}"

    def validate_scheduled_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Choose a date and time in the future.")
        return value

    def validate_property(self, prop):
        if prop.status not in (Property.Status.APPROVED, Property.Status.UNDER_OFFER):
            raise serializers.ValidationError("Site visits can only be booked for live listings.")
        return prop


class OfferSerializer(serializers.ModelSerializer):
    buyer = UserContactSerializer(read_only=True)
    property_title = serializers.CharField(source="property.title", read_only=True)
    asking_price = serializers.DecimalField(source="property.price", max_digits=14, decimal_places=2, read_only=True)
    seller = UserPublicSerializer(source="property.seller", read_only=True)
    broker = UserPublicSerializer(source="property.broker", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    amount_paid = serializers.SerializerMethodField()

    class Meta:
        model = Offer
        fields = [
            "id", "property", "property_title", "asking_price", "buyer", "seller", "broker", "amount", "message",
            "status", "status_display", "response_note", "responded_at", "completed_at", "amount_paid", "created_at",
        ]
        read_only_fields = ["buyer", "status", "response_note", "responded_at", "completed_at"]

    def get_amount_paid(self, obj):
        from apps.payments.models import Payment

        return sum(p.amount for p in obj.payments.all() if p.status == Payment.Status.CONFIRMED)

    def validate_property(self, prop):
        if prop.status != Property.Status.APPROVED:
            raise serializers.ValidationError("This property is not accepting offers.")
        return prop


class CommissionSerializer(serializers.ModelSerializer):
    property_title = serializers.CharField(source="property.title", read_only=True)
    broker = UserPublicSerializer(read_only=True)
    seller = UserPublicSerializer(source="property.seller", read_only=True)

    class Meta:
        model = Commission
        fields = ["id", "broker", "seller", "offer", "property", "property_title", "sale_amount", "rate", "amount",
                  "status", "paid_at", "created_at"]
        read_only_fields = fields


class ReferralSerializer(serializers.ModelSerializer):
    broker = UserContactSerializer(read_only=True)
    buyer = UserContactSerializer(read_only=True)
    provider = UserPublicSerializer(read_only=True)
    buyer_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=Role.BUYER, is_active=True), source="buyer", write_only=True)
    provider_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role__in=[Role.ARCHITECT, Role.CONSTRUCTION], is_verified=True, is_suspended=False),
        source="provider", write_only=True, required=False, allow_null=True)
    property_title = serializers.CharField(source="property.title", read_only=True, default=None)

    class Meta:
        model = Referral
        fields = ["id", "broker", "buyer", "buyer_id", "property", "property_title", "provider", "provider_id", "note",
                  "created_at"]

    def validate_property(self, prop):
        if prop and prop.status != Property.Status.APPROVED:
            raise serializers.ValidationError("Only live listings can be recommended.")
        return prop

    def validate(self, attrs):
        broker = self.context["request"].user
        buyer = attrs["buyer"]
        if not attrs.get("property") and not attrs.get("provider"):
            raise serializers.ValidationError("Recommend a property or a service provider.")
        connected = (
            buyer.enquiries.filter(assigned_to=broker).exists()
            or buyer.site_visits.filter(host=broker).exists()
            or Thread.objects.filter(participants=buyer).filter(participants=broker).exists()
        )
        if not connected:
            raise serializers.ValidationError({"buyer_id": "You can only recommend to buyers who contacted you."})
        return attrs
