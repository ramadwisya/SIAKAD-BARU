from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PengumumanQuerySet(models.QuerySet):
    def tayang(self):
        """Pengumuman yang sudah terbit dan belum kedaluwarsa."""
        sekarang = timezone.now()
        return self.filter(publish_at__lte=sekarang).filter(Q(expired_at__isnull=True) | Q(expired_at__gt=sekarang))


class Pengumuman(models.Model):
    class Kategori(models.TextChoices):
        AKADEMIK = "AKADEMIK", "Akademik"
        UJIAN = "UJIAN", "Ujian (ETS/EAS)"
        KEUANGAN = "KEUANGAN", "Keuangan (UKT)"
        UMUM = "UMUM", "Umum"

    class Lingkup(models.TextChoices):
        JURUSAN = "JURUSAN", "Jurusan (publik)"
        KELAS = "KELAS", "Kelas"

    judul = models.CharField(max_length=200)
    isi = models.TextField()
    kategori = models.CharField(max_length=8, choices=Kategori.choices, default=Kategori.UMUM)
    lingkup = models.CharField(max_length=7, choices=Lingkup.choices, default=Lingkup.JURUSAN)
    kelas = models.ForeignKey(
        "master.Kelas", on_delete=models.CASCADE, null=True, blank=True, related_name="pengumuman"
    )
    is_pinned = models.BooleanField("disematkan", default=False)
    publish_at = models.DateTimeField("terbit", default=timezone.now)
    expired_at = models.DateTimeField("kedaluwarsa", null=True, blank=True)
    penulis = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="pengumuman"
    )
    lampiran = models.FileField(upload_to="pengumuman/%Y/", blank=True)

    objects = PengumumanQuerySet.as_manager()

    class Meta:
        db_table = "pengumuman"
        ordering = ["-is_pinned", "-publish_at"]
        verbose_name_plural = "pengumuman"
        constraints = [
            models.CheckConstraint(
                condition=(Q(lingkup="KELAS", kelas__isnull=False) | Q(lingkup="JURUSAN", kelas__isnull=True)),
                name="ck_pengumuman_lingkup",
            ),
        ]
        indexes = [models.Index(fields=["lingkup", "publish_at"], name="ix_pengumuman_tayang")]

    @property
    def nama_lampiran(self) -> str:
        return Path(self.lampiran.name).name if self.lampiran else ""

    def __str__(self) -> str:
        return self.judul
