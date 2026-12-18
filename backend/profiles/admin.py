from django.contrib import admin

from profiles.models import Organization, OrganizationMembership, UserProfile


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name",)


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "organization")
    list_filter = ("organization",)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "can_manage_users", "updated_at")
    list_filter = ("can_manage_users",)