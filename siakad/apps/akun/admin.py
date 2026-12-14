from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import BlokirIp, Akun, OtpToken


class AkunCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Akun
        fields = ("username", "email")


class AkunChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = Akun
        fields = "__all__"


@admin.register(Akun)
class AkunAdmin(UserAdmin):
    form = AkunChangeForm
    add_form = AkunCreationForm
    list_display = ("username", "email", "peran_tampil", "is_active", "is_staff", "gagal_login", "terkunci_sampai")
    list_filter = ("is_active", "is_staff", "is_superuser", "groups")
    search_fields = ("username", "email")
    ordering = ("username",)
    readonly_fields = ("last_login", "diaktivasi_at", "dibuat_at")
    raw_id_fields = ("mahasiswa", "dosen")
    fieldsets = (
        (None, {"fields": ("username", "email", "password")}),
        ("Identitas", {"fields": ("mahasiswa", "dosen")}),
        ("Status", {"fields": ("is_active", "diaktivasi_at", "gagal_login", "terkunci_sampai", "last_login", "dibuat_at")}),
        ("Hak akses", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("username", "email", "password1", "password2")}),
    )

    @admin.display(description="Peran")
    def peran_tampil(self, obj: Akun) -> str:
        return obj.get_peran_display()


@admin.register(OtpToken)
class OtpTokenAdmin(admin.ModelAdmin):
    list_display = ("akun", "tujuan", "dibuat_at", "kedaluwarsa", "percobaan", "dipakai_at")
    list_filter = ("tujuan",)
    readonly_fields = ("akun", "tujuan", "kode_hash", "kedaluwarsa", "percobaan", "dipakai_at", "dibuat_at")


@admin.register(BlokirIp)
class BlokirIpAdmin(admin.ModelAdmin):
    """Super Admin bisa melihat dan membuka blokir IP (hapus baris atau kosongkan diblokir_sampai)."""

    list_display = ["ip", "gagal", "gagal_terakhir", "diblokir_sampai"]
    search_fields = ["ip"]
