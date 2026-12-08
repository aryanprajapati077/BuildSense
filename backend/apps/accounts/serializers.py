from django.contrib.auth import authenticate, password_validation
from rest_framework import serializers

from buildsense.permissions import Role

from .models import User

PUBLIC_FIELDS = [
    "id", "first_name", "last_name", "display_name", "role", "role_display", "city", "state",
    "company_name", "specialization", "years_experience", "bio", "website", "avatar", "is_verified",
]


class UserPublicSerializer(serializers.ModelSerializer):
    """What other users may see about someone (no email/phone)."""

    display_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = PUBLIC_FIELDS
        read_only_fields = PUBLIC_FIELDS


class UserContactSerializer(UserPublicSerializer):
    """Shown to users who share a record (e.g. buyer and broker on an enquiry)."""

    class Meta(UserPublicSerializer.Meta):
        fields = PUBLIC_FIELDS + ["email", "phone"]
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    is_super_admin = serializers.BooleanField(source="has_full_access", read_only=True)
    admin_pages = serializers.ListField(source="granted_pages", read_only=True)

    class Meta:
        model = User
        fields = PUBLIC_FIELDS + [
            "email", "phone", "license_number", "verification_status", "verification_note",
            "is_suspended", "date_joined", "is_super_admin", "admin_pages", "must_change_password",
        ]
        read_only_fields = [
            "id", "email", "role", "role_display", "display_name", "is_verified", "verification_status",
            "verification_note", "is_suspended", "date_joined",
            "must_change_password",
        ]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    role = serializers.ChoiceField(choices=[(r, dict(Role.CHOICES)[r]) for r in Role.SELF_REGISTER])

    class Meta:
        model = User
        fields = [
            "email", "password", "first_name", "last_name", "role", "phone", "city", "state",
            "company_name", "license_number", "specialization", "years_experience",
        ]
        extra_kwargs = {"first_name": {"required": True}}

    def validate_email(self, value):
        value = value.lower().strip()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        if attrs["role"] == Role.CONSTRUCTION and not attrs.get("company_name"):
            raise serializers.ValidationError({"company_name": "Company name is required for construction companies."})
        user = User(**{k: v for k, v in attrs.items() if k != "password"})
        password_validation.validate_password(attrs["password"], user)
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        # Buyers and sellers are usable immediately; professionals need admin verification
        # before they appear in the public provider directory.
        return User.objects.create_user(password=password, **validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(style={"input_type": "password"})

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"), email=attrs["email"].lower().strip(), password=attrs["password"]
        )
        if not user:
            raise serializers.ValidationError("Invalid email or password.")
        attrs["user"] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField()

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        if self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Choose a password different from the current one.")
        password_validation.validate_password(value, self.context["request"].user)
        return value


class AdminUserSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = PUBLIC_FIELDS + [
            "email", "phone", "license_number", "verification_status", "verification_note", "verified_at",
            "is_suspended", "is_active", "date_joined", "last_login",
        ]
        read_only_fields = ["id", "email", "role", "display_name", "role_display", "verified_at", "date_joined", "last_login"]
