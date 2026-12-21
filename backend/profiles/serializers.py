from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

PROFILE_UPDATE_FIELDS = frozenset(
    {"first_name", "last_name", "email", "phone", "bio"},
)


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    email = serializers.EmailField(required=False, allow_blank=False, max_length=254)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=50)
    bio = serializers.CharField(required=False, allow_blank=True)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError({"detail": "Invalid JSON object."})
        unknown = set(data.keys()) - PROFILE_UPDATE_FIELDS
        if unknown:
            raise serializers.ValidationError(
                {field: ["Unknown field."] for field in sorted(unknown)}
            )
        if "email" in data and data.get("email", "") == "":
            raise serializers.ValidationError({"email": ["This field may not be blank."]})
        return super().to_internal_value(data)

    def validate_email(self, value: str) -> str:
        if value == "":
            raise serializers.ValidationError("This field may not be blank.")
        return value


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context["user"]
        current = attrs.get("current_password", "")
        new_password = attrs.get("new_password", "")
        confirm = attrs.get("confirm_password", "")

        if not user.check_password(current):
            raise serializers.ValidationError({"current_password": "Incorrect password."})

        if not new_password:
            raise serializers.ValidationError({"new_password": "This field may not be blank."})

        if new_password != confirm:
            raise serializers.ValidationError(
                {"confirm_password": "New password and confirmation do not match."}
            )

        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc

        return attrs