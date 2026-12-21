from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from apps.calendar.permissions import MARKETING_TEAM_MEMBER_ROLE


class GrantMarketingTeamMemberCommandTestCase(TestCase):
    def test_command_assigns_marketing_role(self):
        user = User.objects.create_user(username="mkt", password="pass")
        out = StringIO()
        call_command("grant_marketing_team_member", "mkt", stdout=out)
        user.profile.refresh_from_db()
        self.assertEqual(user.profile.role, MARKETING_TEAM_MEMBER_ROLE)

    def test_revoke_clears_marketing_role(self):
        user = User.objects.create_user(username="mkt", password="pass")
        profile = user.profile
        profile.role = MARKETING_TEAM_MEMBER_ROLE
        profile.save(update_fields=["role"])
        out = StringIO()
        call_command("grant_marketing_team_member", "mkt", "--revoke", stdout=out)
        profile.refresh_from_db()
        self.assertEqual(profile.role, "")