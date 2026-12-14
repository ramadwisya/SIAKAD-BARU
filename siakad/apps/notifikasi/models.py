from __future__ import annotations

from django.conf import settings
from django.db import models


class Notifikasi(models.Model):
    akun = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifikasi")
    judul = models.CharField(max_length=200)
    isi = models.TextField(blank=True)
    tautan = models.CharField(max_length=200, blank=True)
    tipe = models.CharField(max_length=20, default="UMUM")
    dibaca_at = models.DateTimeField(null=True, blank=True)
    dibuat_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifikasi"
        ordering = ["-dibuat_at"]
        verbose_name_plural = "notifikasi"
        indexes = [models.Index(fields=["akun", "dibaca_at"], name="ix_notifikasi_akun")]


class AntreanEmail(models.Model):
    """Email non-darurat (notifikasi tugas, pengingat) masuk antrean, lalu dikirim command kirim_email."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Menunggu"
        TERKIRIM = "TERKIRIM", "Terkirim"
        GAGAL = "GAGAL", "Gagal"

    ke = models.EmailField()
    subjek = models.CharField(max_length=200)
    isi_teks = models.TextField()
    isi_html = models.TextField(blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    percobaan = models.PositiveSmallIntegerField(default=0)
    error = models.TextField(blank=True)
    dibuat_at = models.DateTimeField(auto_now_add=True)
    terkirim_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "antrean_email"
        verbose_name = "antrean email"
        verbose_name_plural = "antrean email"
        indexes = [models.Index(fields=["status", "dibuat_at"], name="ix_antrean_status")]


class PreferensiNotifikasi(models.Model):
    akun = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="preferensi_notifikasi"
    )
    email_tugas = models.BooleanField(default=True)
    email_materi_digest = models.BooleanField(default=True)
    email_pengingat = models.BooleanField(default=True)

    class Meta:
        db_table = "preferensi_notifikasi"
        verbose_name_plural = "preferensi notifikasi"
