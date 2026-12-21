from decimal import Decimal

from apps.calendar.models import Activity, CalendarOverlay, Observance


def _format_decimal(value: Decimal) -> str:
    normalized = value.normalize()
    return format(normalized, "f")


def serialize_list_activity(activity: Activity) -> dict:
    end_date = activity.end_date
    return {
        "id": str(activity.id),
        "title": activity.title,
        "start_date": activity.start_date.isoformat(),
        "end_date": end_date.isoformat() if end_date is not None else None,
        "campaign_code": activity.campaign_code,
        "activity_type": activity.activity_type,
    }


def serialize_estimated_revenue(activity: Activity) -> dict | None:
    amount = activity.estimated_revenue_amount
    currency = activity.estimated_revenue_currency
    if amount is None or not currency:
        return None
    return {"amount": _format_decimal(amount), "currency": currency}


def serialize_conversion_metric(activity: Activity) -> dict | None:
    value = activity.conversion_value
    if value is None:
        return None
    return {"value": _format_decimal(value), "unit": "percent"}


def serialize_observance(observance: Observance) -> dict:
    return {
        "id": str(observance.id),
        "name": observance.name,
        "date": observance.date.isoformat(),
    }


def serialize_overlay(overlay: CalendarOverlay) -> dict:
    return {
        "id": str(overlay.id),
        "label": overlay.label,
        "color": overlay.color,
        "start_date": overlay.start_date.isoformat(),
        "end_date": overlay.end_date.isoformat(),
    }


def serialize_activity_detail(activity: Activity) -> dict:
    end_date = activity.end_date
    return {
        "id": str(activity.id),
        "title": activity.title,
        "start_date": activity.start_date.isoformat(),
        "end_date": end_date.isoformat() if end_date is not None else None,
        "campaign_code": activity.campaign_code,
        "activity_type": activity.activity_type,
        "detail": {
            "event": activity.event,
            "event_cover_url": activity.event_cover_url,
            "description": activity.description,
            "ab_testing": activity.ab_testing,
            "disabled": activity.disabled,
            "active_subscribers": activity.active_subscribers,
            "estimated_recipients": activity.estimated_recipients,
            "estimated_revenue": serialize_estimated_revenue(activity),
            "conversion_metric": serialize_conversion_metric(activity),
        },
    }