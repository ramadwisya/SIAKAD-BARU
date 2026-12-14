"""KRS dan nilai.

Nilai akhir TIDAK dihitung di Python. Setiap kali `nilai_komponen` berubah, trigger MySQL memanggil
`sp_hitung_nilai_akhir` yang mengisi tabel `nilai`, lalu trigger pada `nilai` mengonversi angka
menjadi huruf mutu dan bobot. Lihat sql/mysql/.
"""
from __future__ import annotations

from django.db import models
from django.db.models import Q


class Komponen(models.TextChoices):
    """Tiga komponen nilai akhir: Tugas 30%, ETS 35%, EAS 35% (bobot di tabel bobot_komponen)."""

    TUGAS = "TUGAS", "Tugas"
    ETS = "ETS", "ETS"
    EAS = "EAS", "EAS"


class Krs(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draf"
        DIAJUKAN = "DIAJUKAN", "Diajukan"
        DISETUJUI = "DISETUJUI", "Disetujui"
        REVISI = "REVISI", "Perlu revisi"

    mahasiswa = models.ForeignKey("master.Mahasiswa", on_delete=models.PROTECT, related_name="krs")
    semester = models.ForeignKey("master.SemesterAkademik", on_delete=models.PROTECT, related_name="krs")
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.DRAFT)
    total_sks = models.PositiveSmallIntegerField(default=0)
    diajukan_at = models.DateTimeField(null=True, blank=True)
    diputuskan_at = models.DateTimeField(null=True, blank=True)
    diputuskan_oleh = models.ForeignKey(
        "master.Dosen", on_delete=models.PROTECT, null=True, blank=True, related_name="krs_diputuskan"
    )
    catatan = models.TextField(blank=True)

    class Meta:
        db_table = "krs"
        verbose_name = "KRS"
        verbose_name_plural = "KRS"
        constraints = [
            models.UniqueConstraint(fields=["mahasiswa", "semester"], name="uq_krs_mahasiswa_semester"),
        ]
        indexes = [models.Index(fields=["semester", "status"], name="ix_krs_semester_status")]

    def __str__(self) -> str:
        return f"KRS {self.mahasiswa.npm} {self.semester.kode}"


class KrsDetail(models.Model):
    krs = models.ForeignKey(Krs, on_delete=models.CASCADE, related_name="detail")
    kelas = models.ForeignKey("master.Kelas", on_delete=models.PROTECT, related_name="peserta")

    class Meta:
        db_table = "krs_detail"
        verbose_name = "detail KRS"
        verbose_name_plural = "detail KRS"
        constraints = [models.UniqueConstraint(fields=["krs", "kelas"], name="uq_krs_detail")]


class BobotKomponen(models.Model):
    """Bobot seragam satu prodi. Ubah lewat procedure sp_set_bobot_prodi agar total selalu 100."""

    prodi = models.ForeignKey("master.Prodi", on_delete=models.PROTECT, related_name="bobot_komponen")
    komponen = models.CharField(max_length=5, choices=Komponen.choices)
    bobot = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        db_table = "bobot_komponen"
        verbose_name_plural = "bobot komponen"
        constraints = [
            models.UniqueConstraint(fields=["prodi", "komponen"], name="uq_bobot_komponen"),
            models.CheckConstraint(condition=Q(bobot__gte=0, bobot__lte=100), name="ck_bobot_rentang"),
        ]

    def __str__(self) -> str:
        return f"{self.komponen} {self.bobot}%"


class NilaiKomponen(models.Model):
    krs_detail = models.ForeignKey(KrsDetail, on_delete=models.CASCADE, related_name="nilai_komponen")
    komponen = models.CharField(max_length=5, choices=Komponen.choices)
    nilai = models.DecimalField(max_digits=5, decimal_places=2)
    diinput_oleh = models.ForeignKey(
        "master.Dosen", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    diinput_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nilai_komponen"
        verbose_name_plural = "nilai komponen"
        constraints = [
            models.UniqueConstraint(fields=["krs_detail", "komponen"], name="uq_nilai_komponen"),
            models.CheckConstraint(condition=Q(nilai__gte=0, nilai__lte=100), name="ck_nilai_komponen_rentang"),
        ]


class Nilai(models.Model):
    """Nilai akhir per mata kuliah. Diisi oleh database (procedure + trigger)."""

    krs_detail = models.OneToOneField(KrsDetail, on_delete=models.CASCADE, primary_key=True, related_name="nilai")
    nilai_angka = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    huruf = models.ForeignKey(
        "master.SkalaNilai", on_delete=models.PROTECT, null=True, blank=True, db_column="huruf", related_name="+"
    )
    bobot = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    dikunci = models.BooleanField(default=False)
    diperbarui_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "nilai"
        verbose_name_plural = "nilai"
        constraints = [
            models.CheckConstraint(
                condition=Q(nilai_angka__isnull=True) | Q(nilai_angka__gte=0, nilai_angka__lte=100),
                name="ck_nilai_rentang",
            ),
        ]
