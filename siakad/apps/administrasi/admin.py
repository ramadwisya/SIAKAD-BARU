from django.contrib import admin

from .models import BobotKomponen, Krs, KrsDetail, Nilai, NilaiKomponen


class KrsDetailInline(admin.TabularInline):
    model = KrsDetail
    extra = 0
    raw_id_fields = ("kelas",)


@admin.register(Krs)
class KrsAdmin(admin.ModelAdmin):
    list_display = ("mahasiswa", "semester", "status", "total_sks", "diputuskan_oleh")
    list_filter = ("semester", "status")
    search_fields = ("mahasiswa__npm", "mahasiswa__nama")
    raw_id_fields = ("mahasiswa",)
    inlines = [KrsDetailInline]


@admin.register(BobotKomponen)
class BobotKomponenAdmin(admin.ModelAdmin):
    """Hanya untuk dilihat. Perubahan bobot lewat procedure sp_set_bobot_prodi (total wajib 100)."""

    list_display = ("prodi", "komponen", "bobot")

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(NilaiKomponen)
class NilaiKomponenAdmin(admin.ModelAdmin):
    list_display = ("krs_detail", "komponen", "nilai", "diinput_oleh", "diinput_at")
    list_filter = ("komponen",)
    raw_id_fields = ("krs_detail",)


@admin.register(Nilai)
class NilaiAdmin(admin.ModelAdmin):
    list_display = ("krs_detail", "nilai_angka", "huruf", "bobot", "dikunci")
    list_filter = ("dikunci", "huruf")
    readonly_fields = ("nilai_angka", "huruf", "bobot", "diperbarui_at")
