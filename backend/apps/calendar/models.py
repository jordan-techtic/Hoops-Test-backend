import uuid

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models

HEX_COLOR_VALIDATOR = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="Color must be a #RRGGBB hex value.",
)


class Activity(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        DRAFT = "draft", "Draft"
        CANCELLED = "cancelled", "Cancelled"

    class ActivityType(models.TextChoices):
        CONTENT = "content", "Content"
        PROMOTION = "promotion", "Promotion"
        FOCUS = "focus", "Focus"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
    )
    title = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    campaign_code = models.CharField(max_length=64, blank=True, default="")
    activity_type = models.CharField(max_length=32, choices=ActivityType.choices)
    catalog_activity_type = models.ForeignKey(
        "management.ActivityType",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="scheduled_activities",
    )
    event = models.CharField(max_length=255, null=True, blank=True)
    event_cover_url = models.URLField(max_length=2048, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    ab_testing = models.CharField(max_length=255, null=True, blank=True)
    disabled = models.BooleanField(null=True, blank=True)
    active_subscribers = models.IntegerField(null=True, blank=True)
    estimated_recipients = models.IntegerField(null=True, blank=True)
    estimated_revenue_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    estimated_revenue_currency = models.CharField(max_length=3, null=True, blank=True)
    conversion_value = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["start_date", "id"]
        indexes = [
            models.Index(fields=["status", "start_date"]),
            models.Index(fields=["activity_type"]),
        ]

    def effective_end_date(self):
        return self.end_date or self.start_date

    def __str__(self) -> str:
        return self.title


class Observance(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    date = models.DateField()

    class Meta:
        ordering = ["date", "id"]
        indexes = [models.Index(fields=["date"])]

    def __str__(self) -> str:
        return f"{self.name} ({self.date})"


class CalendarOverlay(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(max_length=255)
    color = models.CharField(max_length=7, validators=[HEX_COLOR_VALIDATOR])
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["start_date", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="calendar_overlay_end_on_or_after_start",
            ),
        ]
        indexes = [models.Index(fields=["start_date", "end_date"])]

    def clean(self) -> None:
        super().clean()
        if self.end_date is not None and self.start_date is not None:
            if self.end_date < self.start_date:
                raise ValidationError({"end_date": "end_date must not be before start_date."})

    def save(self, *args, **kwargs) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.label