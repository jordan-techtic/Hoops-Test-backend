"""Case-insensitive unique index on the auth user's email (blank emails are allowed)."""

from django.conf import settings
from django.db import migrations
from django.db.models import Count
from django.db.models.functions import Lower

INDEX_NAME = "profiles_user_email_ci_uniq"


def _user_table(apps, schema_editor):
    User = apps.get_model(settings.AUTH_USER_MODEL)
    quote = schema_editor.quote_name
    return User, quote(User._meta.db_table), quote(User._meta.get_field("email").column)


def add_unique_email_index(apps, schema_editor):
    User, table, column = _user_table(apps, schema_editor)
    duplicates = (
        User.objects.exclude(email="")
        .annotate(email_lower=Lower("email"))
        .values("email_lower")
        .annotate(total=Count("pk"))
        .filter(total__gt=1)
    )
    count = duplicates.count()
    if count:
        raise RuntimeError(
            f"Cannot add the case-insensitive unique index on user email: {count} email "
            "address(es) are used by more than one user (compared case-insensitively). "
            "Give each of those users a distinct email, then run migrate again."
        )
    schema_editor.execute(
        f"CREATE UNIQUE INDEX {schema_editor.quote_name(INDEX_NAME)} "
        f"ON {table} (LOWER({column})) WHERE {column} <> ''"
    )


def drop_unique_email_index(apps, schema_editor):
    schema_editor.execute(f"DROP INDEX IF EXISTS {schema_editor.quote_name(INDEX_NAME)}")


class Migration(migrations.Migration):

    dependencies = [
        ('profiles', '0003_create_missing_profiles'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(add_unique_email_index, drop_unique_email_index),
    ]
