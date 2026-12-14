from django.contrib import admin

from .models import Pengumuman


@admin.register(Pengumuman)
class PengumumanAdmin(admin.ModelAdmin):
    list_display = ("judul", "kategori", "lingkup", "is_pinned", "publish_at", "expired_at", "penulis")
    list_filter = ("kategori", "lingkup", "is_pinned")
    search_fields = ("judul", "isi")
    raw_id_fields = ("kelas",)
    exclude = ("penulis",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.penulis = request.user
        super().save_model(request, obj, form, change)
