from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.calendar.permissions import MARKETING_TEAM_MEMBER_ROLE
from profiles.services import get_or_create_profile


class Command(BaseCommand):
    help = (
        "Assign the Marketing Team Member profile role to an existing user "
        "(required for calendar API access). Creates the profile if it is missing."
    )

    def add_arguments(self, parser):
        parser.add_argument("username", help="Username of the account to update.")
        parser.add_argument(
            "--revoke",
            action="store_true",
            help="Clear the Marketing Team Member role instead of assigning it.",
        )

    def handle(self, *args, **options):
        username = options["username"]
        User = get_user_model()
        try:
            user = User.objects.get(**{User.USERNAME_FIELD: username})
        except User.DoesNotExist:
            raise CommandError(f'User "{username}" does not exist.') from None

        profile = get_or_create_profile(user)
        if options["revoke"]:
            if profile.role != MARKETING_TEAM_MEMBER_ROLE:
                self.stdout.write(f'User "{username}" does not have the marketing role.')
                return
            profile.role = ""
            profile.save(update_fields=["role"])
            self.stdout.write(
                self.style.SUCCESS(f'Removed Marketing Team Member role from "{username}".')
            )
            return

        if profile.role == MARKETING_TEAM_MEMBER_ROLE:
            self.stdout.write(f'User "{username}" already has the Marketing Team Member role.')
            return

        profile.role = MARKETING_TEAM_MEMBER_ROLE
        profile.save(update_fields=["role"])
        self.stdout.write(
            self.style.SUCCESS(f'User "{username}" is now a Marketing Team Member.')
        )
        if not user.is_active:
            self.stderr.write(
                self.style.WARNING(f'User "{username}" is inactive and cannot sign in yet.')
            )