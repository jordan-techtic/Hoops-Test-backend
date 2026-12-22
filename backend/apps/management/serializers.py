from rest_framework import serializers, status
from rest_framework.response import Response

CATEGORY_CREATE_FIELDS = frozenset({"name", "description"})
CATEGORY_UPDATE_FIELDS = frozenset({"name", "description", "status"})
CATEGORY_STATUS_FIELDS = frozenset({"status"})


def field_error_response(errors) -> Response:
    payload: dict[str, list[str]] = {}
    for field, messages in errors.items():
        if not isinstance(messages, list):
            messages = [messages]
        payload[str(field)] = [str(message) for message in messages]
    return Response({"errors": payload}, status=status.HTTP_400_BAD_REQUEST)


def _require_object(data) -> dict:
    if not isinstance(data, dict):
        raise serializers.ValidationError({"detail": "Invalid JSON object."})
    return data


def _reject_unknown(data: dict, allowed: frozenset[str]) -> None:
    unknown = set(data.keys()) - allowed
    if unknown:
        raise serializers.ValidationError(
            {field: ["Unknown field."] for field in sorted(unknown)}
        )


def _normalize_name(value):
    if value is None or (isinstance(value, str) and value.strip() == ""):
        raise serializers.ValidationError("This field may not be blank.")
    if not isinstance(value, str):
        value = str(value)
    name = value.strip()
    if not name:
        raise serializers.ValidationError("This field may not be blank.")
    return name


def _normalize_description(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return value


class CategoryCreateSerializer(serializers.Serializer):
    name = serializers.CharField(allow_blank=False)
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def to_internal_value(self, data):
        data = _require_object(data)
        _reject_unknown(data, CATEGORY_CREATE_FIELDS)
        if "name" not in data:
            raise serializers.ValidationError({"name": ["This field is required."]})
        return super().to_internal_value(data)

    def validate_name(self, value: str) -> str:
        return _normalize_name(value)

    def validate_description(self, value) -> str:
        return _normalize_description(value)


class CategoryUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, allow_blank=False)
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    status = serializers.BooleanField(required=False)

    def to_internal_value(self, data):
        data = _require_object(data)
        _reject_unknown(data, CATEGORY_UPDATE_FIELDS)
        return super().to_internal_value(data)

    def validate_name(self, value: str) -> str:
        return _normalize_name(value)

    def validate_description(self, value) -> str:
        return _normalize_description(value)


class CategoryStatusSerializer(serializers.Serializer):
    status = serializers.BooleanField()

    def to_internal_value(self, data):
        data = _require_object(data)
        _reject_unknown(data, CATEGORY_STATUS_FIELDS)
        if "status" not in data:
            raise serializers.ValidationError({"status": ["This field is required."]})
        return super().to_internal_value(data)
