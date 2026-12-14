from django.contrib import admin

from .models import AturanPengingat, Materi, NotifikasiTugas, PengumpulanTugas, Pertemuan, Presensi, Topik, Tugas


class MateriInline(admin.TabularInline):
    model = Materi
    extra = 0
    fields = ["judul", "tipe", "file", "url", "diunggah_oleh"]


@admin.register(Topik)
class TopikAdmin(admin.ModelAdmin):
    list_display = ["judul", "kelas", "urutan"]
    list_filter = ["kelas__semester"]
    search_fields = ["judul", "kelas__mata_kuliah__nama"]
    list_select_related = ["kelas__mata_kuliah"]
    inlines = [MateriInline]


@admin.register(Pertemuan)
class PertemuanAdmin(admin.ModelAdmin):
    list_display = ["kelas", "pertemuan_ke", "tanggal", "status", "topik"]
    list_filter = ["status", "kelas__semester"]
    search_fields = ["kelas__mata_kuliah__nama", "topik"]
    list_select_related = ["kelas__mata_kuliah"]
    date_hierarchy = "tanggal"


@admin.register(Presensi)
class PresensiAdmin(admin.ModelAdmin):
    """Hanya baca: presensi diisi dosen dari halaman kelas agar validasi dan audit selalu berjalan."""

    list_display = ["pertemuan", "mahasiswa", "status", "dicatat_oleh", "diubah_at"]
    list_filter = ["status", "pertemuan__kelas__semester"]
    search_fields = ["mahasiswa__npm", "mahasiswa__nama", "pertemuan__kelas__mata_kuliah__nama"]
    list_select_related = ["pertemuan__kelas__mata_kuliah", "mahasiswa", "dicatat_oleh"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ---------------------------------------------------------------- tahap 2: tugas
@admin.register(Tugas)
class TugasAdmin(admin.ModelAdmin):
    list_display = ["judul", "kelas", "tenggat", "terima_terlambat", "dibuat_oleh"]
    list_filter = ["kelas__semester", "terima_terlambat"]
    search_fields = ["judul", "kelas__mata_kuliah__nama"]
    list_select_related = ["kelas__mata_kuliah", "dibuat_oleh"]
    date_hierarchy = "tenggat"


@admin.register(PengumpulanTugas)
class PengumpulanTugasAdmin(admin.ModelAdmin):
    """Hanya baca: pengumpulan dan nilai lewat halaman tugas agar trigger tenggat dan audit selalu berjalan."""

    list_display = ["tugas", "mahasiswa", "dikumpulkan_at", "terlambat", "nilai"]
    list_filter = ["terlambat", "tugas__kelas__semester"]
    search_fields = ["mahasiswa__npm", "mahasiswa__nama", "tugas__judul"]
    list_select_related = ["tugas", "mahasiswa"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AturanPengingat)
class AturanPengingatAdmin(admin.ModelAdmin):
    """Ubah jam atau nonaktifkan pengingat di sini; event ev_pengingat_tugas membaca tabel ini setiap jalan."""

    list_display = ["kode", "label", "jam_sebelum", "aktif"]
    list_editable = ["aktif"]


@admin.register(NotifikasiTugas)
class NotifikasiTugasAdmin(admin.ModelAdmin):
    list_display = ["tugas", "mahasiswa", "kode_trigger", "dibuat_at"]
    list_filter = ["kode_trigger"]
    search_fields = ["mahasiswa__npm", "tugas__judul"]
    list_select_related = ["tugas", "mahasiswa"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

