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
