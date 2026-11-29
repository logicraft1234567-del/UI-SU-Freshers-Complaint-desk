from django.contrib import admin

from .models import Activity, Category, Complaint


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    """Read-only audit trail."""
    list_display = ("created_at", "verb", "actor", "complaint", "detail")
    list_filter = ("verb",)
    search_fields = ("detail", "complaint__reference")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    """Complaints are handled in the executive portal. This view is read-only for audit and support."""
    list_display = ("reference", "subject", "category", "urgency", "status", "created_at")
    list_filter = ("status", "urgency", "category")
    search_fields = ("reference", "subject")
    exclude = ("contact_name", "contact_email", "contact_phone")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
