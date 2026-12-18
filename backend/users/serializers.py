from rest_framework import serializers

from users.services import ACCOUNT_STATUS_ACTIVE, ACCOUNT_STATUS_INACTIVE


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError({"detail": "Invalid JSON object."})
        if "email" not in data:
            raise serializers.ValidationError({"email": ["This field is required."]})
        raw_email = data.get("email")
        if raw_email is None or (isinstance(raw_email, str) and raw_email.strip() == ""):
            raise serializers.ValidationError({"email": ["This field may not be blank."]})
        return super().to_internal_value(data)


class UserStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[ACCOUNT_STATUS_ACTIVE, ACCOUNT_STATUS_INACTIVE])