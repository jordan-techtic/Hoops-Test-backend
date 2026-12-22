import re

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


HOLIDAY_CREATE_FIELDS = frozenset({"name", "start_date", "end_date"})
HOLIDAY_UPDATE_FIELDS = frozenset({"name", "start_date", "end_date", "status"})
END_BEFORE_START_MESSAGE = "End date must not be before start date."


def _reject_end_before_start(start_date, end_date) -> None:
    if start_date is not None and end_date is not None and end_date < start_date:
        raise serializers.ValidationError({"end_date": [END_BEFORE_START_MESSAGE]})


class HolidayCreateSerializer(serializers.Serializer):
    name = serializers.CharField(allow_blank=False)
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    def to_internal_value(self, data):
        data = _require_object(data)
        _reject_unknown(data, HOLIDAY_CREATE_FIELDS)
        missing = [field for field in ("name", "start_date", "end_date") if field not in data]
        if missing:
            raise serializers.ValidationError(
                {field: ["This field is required."] for field in missing}
            )
        return super().to_internal_value(data)

    def validate_name(self, value: str) -> str:
        return _normalize_name(value)

    def validate(self, attrs):
        _reject_end_before_start(attrs.get("start_date"), attrs.get("end_date"))
        return attrs


class HolidayUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, allow_blank=False)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    status = serializers.BooleanField(required=False)

    def to_internal_value(self, data):
        data = _require_object(data)
        _reject_unknown(data, HOLIDAY_UPDATE_FIELDS)
        return super().to_internal_value(data)

    def validate_name(self, value: str) -> str:
        return _normalize_name(value)

    def validate(self, attrs):
        _reject_end_before_start(attrs.get("start_date"), attrs.get("end_date"))
        return attrs


class HolidayStatusSerializer(CategoryStatusSerializer):
    pass


ACTIVITY_TYPE_CREATE_FIELDS = frozenset(
    {"name", "icon", "description", "category_id", "color"}
)
ACTIVITY_TYPE_UPDATE_FIELDS = frozenset(
    {"name", "icon", "description", "category_id", "color", "status"}
)
COLOR_PATTERN = re.compile(r"^#?([0-9A-Fa-f]{6})$")
INVALID_COLOR_MESSAGE = "Enter a valid six-digit hexadecimal color code."
INVALID_CATEGORY_MESSAGE = "Invalid category."
INACTIVE_CATEGORY_MESSAGE = "Only active categories can be selected."


def _normalize_optional_text(value):
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    stripped = value.strip()
    return stripped or None


def _normalize_color(value):
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    stripped = value.strip()
    if stripped == "":
        return None
    match = COLOR_PATTERN.fullmatch(stripped)
    if not match:
        raise serializers.ValidationError(INVALID_COLOR_MESSAGE)
    return f"#{match.group(1)}"


class ActivityTypeCreateSerializer(serializers.Serializer):
    name = serializers.CharField(allow_blank=False)
    icon = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    color = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def to_internal_value(self, data):
        data = _require_object(data)
        _reject_unknown(data, ACTIVITY_TYPE_CREATE_FIELDS)
        if "name" not in data:
            raise serializers.ValidationError({"name": ["This field is required."]})
        return super().to_internal_value(data)

    def validate_name(self, value: str) -> str:
        return _normalize_name(value)

    def validate_icon(self, value):
        return _normalize_optional_text(value)

    def validate_description(self, value):
        return _normalize_optional_text(value)

    def validate_color(self, value):
        return _normalize_color(value)


class ActivityTypeUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, allow_blank=False)
    icon = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    color = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    status = serializers.BooleanField(required=False)

    def to_internal_value(self, data):
        data = _require_object(data)
        _reject_unknown(data, ACTIVITY_TYPE_UPDATE_FIELDS)
        return super().to_internal_value(data)

    def validate_name(self, value: str) -> str:
        return _normalize_name(value)

    def validate_icon(self, value):
        return _normalize_optional_text(value)

    def validate_description(self, value):
        return _normalize_optional_text(value)

    def validate_color(self, value):
        return _normalize_color(value)


class ActivityTypeStatusSerializer(CategoryStatusSerializer):
    pass
