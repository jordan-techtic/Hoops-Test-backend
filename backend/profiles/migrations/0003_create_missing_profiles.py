from django.conf import settings
from django.db import migrations


def create_missing_profiles(apps, schema_editor):
    User = apps.get_model(settings.AUTH_USER_MODEL)
    UserProfile = apps.get_model("profiles", "UserProfile")
    existing = UserProfile.objects.values_list("user_id", flat=True)
    missing = User.objects.exclude(pk__in=existing).values_list("pk", flat=True)
    UserProfile.objects.bulk_create(
        [UserProfile(user_id=user_id) for user_id in missing.iterator()],
        batch_size=500,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('profiles', '0002_userprofile_last_active_at'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(create_missing_profiles, migrations.RunPython.noop),
    ]
