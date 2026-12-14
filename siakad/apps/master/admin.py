from django.contrib import admin

from . import models as m


@admin.register(m.Prodi)
class ProdiAdmin(admin.ModelAdmin):
    list_display = ("kode", "nama", "jenjang", "kaprodi")
    autocomplete_fields = ("kaprodi",)


@admin.register(m.SemesterAkademik)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("kode", "tahun_ajaran", "jenis", "is_aktif", "krs_mulai", "krs_selesai")
    list_filter = ("jenis", "is_aktif")


@admin.register(m.SkalaNilai)
class SkalaNilaiAdmin(admin.ModelAdmin):
    list_display = ("huruf", "batas_bawah", "batas_atas", "bobot", "lulus")


@admin.register(m.KelompokUKT)
class KelompokUKTAdmin(admin.ModelAdmin):
    list_display = ("golongan", "nominal")


@admin.register(m.PengaturanAkademik)
class PengaturanAdmin(admin.ModelAdmin):
    list_display = ("kunci", "nilai", "keterangan")


@admin.register(m.Dosen)
class DosenAdmin(admin.ModelAdmin):
    list_display = ("nip", "nama_lengkap", "email", "is_aktif")
    search_fields = ("nip", "nama", "email")


@admin.register(m.Mahasiswa)
class MahasiswaAdmin(admin.ModelAdmin):
    list_display = ("npm", "nama", "angkatan", "status", "dosen_wali", "kelompok_ukt")
    list_filter = ("angkatan", "status")
    search_fields = ("npm", "nama", "email")
    autocomplete_fields = ("dosen_wali",)


class PrasyaratInline(admin.TabularInline):
    model = m.PrasyaratMK
    fk_name = "mata_kuliah"
    extra = 0


@admin.register(m.MataKuliah)
class MataKuliahAdmin(admin.ModelAdmin):
    list_display = ("kode", "nama", "sks", "jenis", "semester_paket")
    list_filter = ("jenis", "semester_paket")
    search_fields = ("kode", "nama")
    inlines = [PrasyaratInline]


class KelasDosenInline(admin.TabularInline):
    model = m.KelasDosen
    extra = 0
    autocomplete_fields = ("dosen",)


@admin.register(m.Kelas)
class KelasAdmin(admin.ModelAdmin):
    list_display = ("mata_kuliah", "kode_kelas", "semester", "hari", "jam_mulai", "jam_selesai", "ruang", "kuota")
    list_filter = ("semester", "hari")
    search_fields = ("mata_kuliah__nama", "kode_kelas")
    inlines = [KelasDosenInline]
