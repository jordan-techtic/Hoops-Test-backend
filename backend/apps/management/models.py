from django.db import models


class Category(models.Model):
    name = models.TextField()
    description = models.TextField(blank=True, default="")
    status = models.BooleanField(default=True)
    created_date = models.DateTimeField(auto_now_add=True, editable=False)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["status"]),
        ]

    def __str__(self) -> str:
        return self.name


class Holiday(models.Model):
    name = models.TextField()
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="management_holiday_end_on_or_after_start",
            ),
        ]
        indexes = [
            models.Index(fields=["start_date", "end_date"]),
        ]

    def __str__(self) -> str:
        return self.name


class ActivityType(models.Model):
    """Catalog activity type. A category referenced here cannot be deleted."""

    title = models.TextField()
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="activity_types",
    )

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return self.title
