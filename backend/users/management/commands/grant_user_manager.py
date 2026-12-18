from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from profiles.services import get_or_create_profile


class Command(BaseCommand):
    help = (
        "Grant user-management permission (profile.can_manage_users) to an existing user, "
        "creating the profile if it is missing."
    )

    def add_arguments(self, parser):
        parser.add_argument("username", help="Username of the account to grant.")

    def handle(self, *args, **options):
        username = options["username"]
        User = get_user_model()
        try:
            user = User.objects.get(**{User.USERNAME_FIELD: username})
        except User.DoesNotExist:
            raise CommandError(f'User "{username}" does not exist.') from None

        profile = get_or_create_profile(user)
        if profile.can_manage_users:
            self.stdout.write(f'User "{username}" can already manage users.')
            return

        profile.can_manage_users = True
        profile.save(update_fields=["can_manage_users"])
        self.stdout.write(self.style.SUCCESS(f'User "{username}" can now manage users.'))
        if not user.is_active:
            self.stderr.write(
                self.style.WARNING(f'User "{username}" is inactive and cannot sign in yet.')
            )
