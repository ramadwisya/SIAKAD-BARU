"""Tagihan UKT dan pembayaran (tanpa cicilan dan keringanan: UKT dilunasi penuh).

Status Lunas diubah oleh trigger `trg_pembayaran_ai` setelah baris pembayaran masuk,
bukan oleh kode aplikasi. Pembayaran dicatat oleh Superadmin.
"""
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import Q


class TagihanUKT(models.Model):
    class Status(models.TextChoices):
        BELUM = "BELUM", "Belum lunas"
        LUNAS = "LUNAS", "Lunas"

    mahasiswa = models.ForeignKey("master.Mahasiswa", on_delete=models.PROTECT, related_name="tagihan_ukt")
    semester = models.ForeignKey("master.SemesterAkademik", on_delete=models.PROTECT, related_name="tagihan_ukt")
    nominal = models.DecimalField(max_digits=12, decimal_places=0)
    no_va = models.CharField("nomor virtual account", max_length=20, unique=True)
    jatuh_tempo = models.DateField()
    status = models.CharField(max_length=7, choices=Status.choices, default=Status.BELUM)
    lunas_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "tagihan_ukt"
        verbose_name = "tagihan UKT"
        verbose_name_plural = "tagihan UKT"
        constraints = [
            models.UniqueConstraint(fields=["mahasiswa", "semester"], name="uq_tagihan_mahasiswa_semester"),
            models.CheckConstraint(condition=Q(nominal__gte=0), name="ck_tagihan_nominal"),
        ]

    def __str__(self) -> str:
        return f"UKT {self.mahasiswa.npm} {self.semester.kode}"


class Pembayaran(models.Model):
    tagihan = models.ForeignKey(TagihanUKT, on_delete=models.PROTECT, related_name="pembayaran")
    bank = models.CharField(max_length=30)
    no_referensi = models.CharField(max_length=40, unique=True)
    jumlah = models.DecimalField(max_digits=12, decimal_places=0)
    dibayar_at = models.DateTimeField()
    dicatat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+")  # akun Superadmin yang mencatat
    dibuat_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pembayaran"
        verbose_name_plural = "pembayaran"
        constraints = [models.CheckConstraint(condition=Q(jumlah__gt=0), name="ck_pembayaran_jumlah")]
