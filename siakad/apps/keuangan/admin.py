from django import forms
from django.contrib import admin

from .models import Pembayaran, TagihanUKT


@admin.register(TagihanUKT)
class TagihanUKTAdmin(admin.ModelAdmin):
    list_display = ("mahasiswa", "semester", "nominal", "no_va", "jatuh_tempo", "status", "lunas_at")
    list_filter = ("semester", "status")
    search_fields = ("mahasiswa__npm", "mahasiswa__nama", "no_va")
    raw_id_fields = ("mahasiswa",)
    readonly_fields = ("status", "lunas_at")  # status diubah oleh trigger pembayaran


class PembayaranForm(forms.ModelForm):
    class Meta:
        model = Pembayaran
        fields = ["tagihan", "bank", "no_referensi", "jumlah", "dibayar_at"]

    def clean(self):
        data = super().clean()
        t = data.get("tagihan")
        # Pesan ramah lebih dulu; trigger trg_pembayaran_bi tetap menjaga di tingkat database.
        if t and t.status == TagihanUKT.Status.LUNAS and not self.instance.pk:
            raise forms.ValidationError("Tagihan ini sudah lunas.")
        return data


@admin.register(Pembayaran)
class PembayaranAdmin(admin.ModelAdmin):
    """Superadmin mencatat pembayaran (juga 'Simulasi Bank' untuk demo); trigger melunasi tagihan."""

    form = PembayaranForm
    list_display = ("tagihan", "bank", "no_referensi", "jumlah", "dibayar_at", "dicatat_oleh")
    list_filter = ("bank",)
    search_fields = ("tagihan__no_va", "no_referensi", "tagihan__mahasiswa__npm")
    raw_id_fields = ("tagihan",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.dicatat_oleh = request.user
        super().save_model(request, obj, form, change)
