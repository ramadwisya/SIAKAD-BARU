from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("waktu", "tabel", "record_id", "aksi", "oleh")
    list_filter = ("tabel", "aksi")
    search_fields = ("record_id", "oleh")

    # Audit log hanya boleh dibaca.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser
