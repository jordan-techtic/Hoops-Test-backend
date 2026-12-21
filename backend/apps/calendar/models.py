import uuid

from django.db import models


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