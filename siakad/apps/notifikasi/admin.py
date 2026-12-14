from django.contrib import admin

from .models import AntreanEmail, Notifikasi


@admin.register(Notifikasi)
class NotifikasiAdmin(admin.ModelAdmin):
    list_display = ("akun", "judul", "tipe", "dibuat_at", "dibaca_at")
    list_filter = ("tipe",)


@admin.register(AntreanEmail)
class AntreanEmailAdmin(admin.ModelAdmin):
    list_display = ("ke", "subjek", "status", "percobaan", "dibuat_at", "terkirim_at")
    list_filter = ("status",)
