from django.contrib import admin

from users.models import UserInvitation


@admin.register(UserInvitation)
class UserInvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "access", "status", "invited_by", "created_at")
    search_fields = ("email",)
    list_filter = ("status", "access")