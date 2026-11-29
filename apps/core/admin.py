from django.contrib import admin

from .models import (Announcement, CampusLocation, DirectoryEntry, EmergencyContact, FAQ, Feedback, GuideSection, SiteSetting)

admin.site.site_header = "UI'SU Freshers Desk — site content"
admin.site.site_title = "Freshers Desk admin"
admin.site.index_title = "Content UI'SU must supply and maintain"


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not SiteSetting.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(EmergencyContact)
class EmergencyContactAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "available", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "is_pinned", "is_published", "published_at")
    list_filter = ("is_published", "is_pinned")


@admin.register(GuideSection)
class GuideSectionAdmin(admin.ModelAdmin):
    list_display = ("title", "order", "is_published")
    list_editable = ("order", "is_published")


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "order", "is_published")
    list_editable = ("order", "is_published")


@admin.register(CampusLocation)
class CampusLocationAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "latitude", "longitude", "order", "is_published")
    list_editable = ("order", "is_published")


@admin.register(DirectoryEntry)
class DirectoryEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "group", "role", "phone", "email", "is_published")
    list_filter = ("group", "is_published")
    search_fields = ("name", "role")


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "rating", "is_reviewed")
    list_filter = ("kind", "is_reviewed")
