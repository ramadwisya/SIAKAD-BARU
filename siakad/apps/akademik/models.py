"""Model modul Akademik (LMS) tahap 1: topik, materi, pertemuan, presensi.

Aturan yang dijaga database (lihat juga sql/mysql/06_akademik.sql):
- BR-11: 15 pertemuan per kelas -> UNIQUE (kelas, pertemuan_ke) + CHECK 1-15.
- BR-11: satu catatan presensi per mahasiswa per pertemuan -> UNIQUE (pertemuan, mahasiswa).
- BR-08: presensi hanya untuk peserta kelas (KRS Disetujui) -> trigger trg_presensi_bi.
- BR-12: kelayakan ujian dihitung function fn_layak_ujian, bukan di Python.
- BR-18: perubahan status presensi dicatat trigger trg_presensi_au ke audit_log.
"""
from __future__ import annotations

from pathlib import Path

from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

JUMLAH_PERTEMUAN = 15
EKSTENSI_MATERI = ["pdf", "ppt", "pptx", "doc", "docx", "xls", "xlsx", "csv", "ipynb", "py", "sql", "txt", "md",
                   "zip", "png", "jpg", "jpeg"]
UKURAN_MAKS_MATERI_MB = 20


class Topik(models.Model):
    """Pengelompokan materi dalam satu kelas (mis. 'Minggu 3 - Indexing')."""

    kelas = models.ForeignKey("master.Kelas", on_delete=models.CASCADE, related_name="topik")
    judul = models.CharField(max_length=150)
    urutan = models.PositiveSmallIntegerField()

    class Meta:
        db_table = "topik"
        ordering = ["urutan"]
        verbose_name_plural = "topik"
        constraints = [models.UniqueConstraint(fields=["kelas", "urutan"], name="uq_topik_urutan")]

    def __str__(self) -> str:
        return f"{self.urutan}. {self.judul}"


def _lokasi_materi(instance: "Materi", nama_file: str) -> str:
    """media/materi/<kelas_id>/<nama-file>.<ext>; nama dibersihkan, bentrok nama ditangani storage."""
    asli = Path(nama_file)
    nama = slugify(asli.stem)[:80] or "materi"
    return f"materi/{instance.topik.kelas_id}/{nama}{asli.suffix.lower()}"


class Materi(models.Model):
    class Tipe(models.TextChoices):
        FILE = "FILE", "File"
        LINK = "LINK", "Tautan"

    topik = models.ForeignKey(Topik, on_delete=models.CASCADE, related_name="materi")
    judul = models.CharField(max_length=150)
    tipe = models.CharField(max_length=4, choices=Tipe.choices)
    file = models.FileField(
        upload_to=_lokasi_materi, blank=True, max_length=255,
        validators=[FileExtensionValidator(EKSTENSI_MATERI)],
    )
    url = models.URLField(blank=True, max_length=500)
    diunggah_oleh = models.ForeignKey(
        "master.Dosen", on_delete=models.PROTECT, null=True, blank=True, related_name="materi_diunggah"
    )
    dibuat_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "materi"
        ordering = ["dibuat_at"]
        verbose_name_plural = "materi"
        constraints = [
            # Materi FILE wajib punya file, materi LINK wajib punya url.
            models.CheckConstraint(
                condition=(Q(tipe="FILE") & ~Q(file="")) | (Q(tipe="LINK") & ~Q(url="")),
                name="ck_materi_isi",
            ),
        ]

    def __str__(self) -> str:
        return self.judul

    @property
    def nama_file(self) -> str:
        return Path(self.file.name).name if self.file else ""


class Pertemuan(models.Model):
    class Status(models.TextChoices):
        DIJADWALKAN = "DIJADWALKAN", "Dijadwalkan"
        SELESAI = "SELESAI", "Selesai"

    kelas = models.ForeignKey("master.Kelas", on_delete=models.CASCADE, related_name="pertemuan")
    pertemuan_ke = models.PositiveSmallIntegerField()
    tanggal = models.DateField()
    topik = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=11, choices=Status.choices, default=Status.DIJADWALKAN)
    dicatat_oleh = models.ForeignKey(
        "master.Dosen", on_delete=models.PROTECT, null=True, blank=True, related_name="pertemuan_dicatat"
    )
    diperbarui_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pertemuan"
        ordering = ["pertemuan_ke"]
        verbose_name_plural = "pertemuan"
        constraints = [
            models.UniqueConstraint(fields=["kelas", "pertemuan_ke"], name="uq_pertemuan"),
            models.CheckConstraint(
                condition=Q(pertemuan_ke__gte=1, pertemuan_ke__lte=JUMLAH_PERTEMUAN), name="ck_pertemuan_ke"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kelas} - P{self.pertemuan_ke}"


class Presensi(models.Model):
    """Satu baris per mahasiswa per pertemuan. Izin dan Sakit dihitung hadir untuk syarat ujian (BR-12)."""

    class Status(models.TextChoices):
        HADIR = "H", "Hadir"
        IZIN = "I", "Izin"
        SAKIT = "S", "Sakit"
        ALPA = "A", "Alpa"

    pertemuan = models.ForeignKey(Pertemuan, on_delete=models.CASCADE, related_name="presensi")
    mahasiswa = models.ForeignKey("master.Mahasiswa", on_delete=models.PROTECT, related_name="presensi")
    status = models.CharField(max_length=1, choices=Status.choices)
    dicatat_oleh = models.ForeignKey(
        "master.Dosen", on_delete=models.PROTECT, null=True, blank=True, related_name="presensi_dicatat"
    )
    diubah_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "presensi"
        verbose_name_plural = "presensi"
        constraints = [
            models.UniqueConstraint(fields=["pertemuan", "mahasiswa"], name="uq_presensi"),
            models.CheckConstraint(condition=Q(status__in=["H", "I", "S", "A"]), name="ck_presensi_status"),
        ]

    def __str__(self) -> str:
        return f"{self.pertemuan} {self.mahasiswa_id}: {self.status}"


# ====================================================================== tahap 2: tugas (proposal 3.3.3 no. 13-15)
EKSTENSI_TUGAS = ["pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "csv", "ipynb", "py", "r", "sql", "txt", "md",
                  "zip", "png", "jpg", "jpeg"]
UKURAN_MAKS_TUGAS_MB = 20


def _lokasi_lampiran_tugas(instance: "Tugas", nama_file: str) -> str:
    asli = Path(nama_file)
    return f"tugas/{instance.kelas_id}/soal/{slugify(asli.stem)[:80] or 'soal'}{asli.suffix.lower()}"


def _lokasi_jawaban(instance: "PengumpulanTugas", nama_file: str) -> str:
    asli = Path(nama_file)
    return (f"tugas/{instance.tugas.kelas_id}/{instance.tugas_id}/"
            f"{instance.mahasiswa.npm}-{slugify(asli.stem)[:60] or 'jawaban'}{asli.suffix.lower()}")


class Tugas(models.Model):
    """tugas_kuliah pada proposal. INSERT memicu trg_tugas_ai -> notifikasi TUGAS_BARU ke seluruh peserta."""

    kelas = models.ForeignKey("master.Kelas", on_delete=models.CASCADE, related_name="tugas")
    judul = models.CharField(max_length=150)
    deskripsi = models.TextField(blank=True)
    lampiran = models.FileField(upload_to=_lokasi_lampiran_tugas, blank=True, max_length=255,
                                validators=[FileExtensionValidator(EKSTENSI_TUGAS)])
    tenggat = models.DateTimeField()
    terima_terlambat = models.BooleanField(default=False)
    dibuat_oleh = models.ForeignKey("master.Dosen", on_delete=models.PROTECT, null=True, blank=True,
                                    related_name="tugas_dibuat")
    dibuat_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tugas"
        ordering = ["tenggat"]
        verbose_name_plural = "tugas"
        indexes = [models.Index(fields=["kelas", "tenggat"], name="ix_tugas_kelas_tenggat")]

    def __str__(self) -> str:
        return self.judul

    @property
    def nama_lampiran(self) -> str:
        return Path(self.lampiran.name).name if self.lampiran else ""


class PengumpulanTugas(models.Model):
    """pengumpulan_tugas pada proposal: satu jawaban per mahasiswa per tugas (boleh diganti sebelum tenggat).

    trg_pengumpulan_bi/bu menolak non-peserta dan pengumpulan lewat tenggat (kecuali tugas menerima
    keterlambatan) serta mengisi kolom terlambat. trg_pengumpulan_au mengaudit perubahan nilai.
    """

    tugas = models.ForeignKey(Tugas, on_delete=models.CASCADE, related_name="pengumpulan")
    mahasiswa = models.ForeignKey("master.Mahasiswa", on_delete=models.CASCADE, related_name="pengumpulan_tugas")
    file = models.FileField(upload_to=_lokasi_jawaban, max_length=255, validators=[FileExtensionValidator(EKSTENSI_TUGAS)])
    catatan = models.TextField(blank=True)
    dikumpulkan_at = models.DateTimeField()
    terlambat = models.BooleanField(default=False)
    nilai = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    catatan_dosen = models.TextField(blank=True, help_text="Umpan balik dosen untuk mahasiswa (tampil di halaman tugas).")
    dinilai_oleh = models.ForeignKey("master.Dosen", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    dinilai_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "pengumpulan_tugas"
        verbose_name_plural = "pengumpulan tugas"
        constraints = [
            models.UniqueConstraint(fields=["tugas", "mahasiswa"], name="uq_pengumpulan"),
            models.CheckConstraint(condition=Q(nilai__isnull=True) | Q(nilai__gte=0, nilai__lte=100),
                                   name="ck_pengumpulan_nilai"),
        ]

    def __str__(self) -> str:
        return f"{self.tugas} - {self.mahasiswa_id}"

    @property
    def nama_file(self) -> str:
        return Path(self.file.name).name if self.file else ""


class AturanPengingat(models.Model):
    """Tabel aturan batas jam pengingat (proposal 2.1 "Pengingat Tugas"). Diisi oleh 08_tugas.sql.

    Contoh: H-7 = 168 jam, H-3 = 72 jam, H-1 = 24 jam, J-3 = 3 jam (untuk tenggat singkat).
    """

    kode = models.CharField(max_length=10, primary_key=True)
    label = models.CharField(max_length=60)
    jam_sebelum = models.PositiveSmallIntegerField()
    aktif = models.BooleanField(default=True)

    class Meta:
        db_table = "aturan_pengingat"
        ordering = ["-jam_sebelum"]
        verbose_name_plural = "aturan pengingat"
        constraints = [models.CheckConstraint(condition=Q(jam_sebelum__gt=0), name="ck_aturan_jam")]

    def __str__(self) -> str:
        return f"{self.kode} ({self.jam_sebelum} jam)"


class NotifikasiTugas(models.Model):
    """notifikasi_tugas pada proposal: catatan pengingat per tugas per mahasiswa per pemicu.

    UNIQUE (tugas, mahasiswa, kode_trigger) memastikan satu pemicu tidak terkirim dua kali walaupun
    event scheduler berjalan berulang. Isi notifikasi web ada di tabel notifikasi, email di antrean_email.
    """

    tugas = models.ForeignKey(Tugas, on_delete=models.CASCADE, related_name="notifikasi_tugas")
    mahasiswa = models.ForeignKey("master.Mahasiswa", on_delete=models.CASCADE, related_name="notifikasi_tugas")
    kode_trigger = models.CharField(max_length=12)
    notifikasi = models.ForeignKey("notifikasi.Notifikasi", on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+")
    dibuat_at = models.DateTimeField()

    class Meta:
        db_table = "notifikasi_tugas"
        verbose_name_plural = "notifikasi tugas"
        constraints = [models.UniqueConstraint(fields=["tugas", "mahasiswa", "kode_trigger"], name="uq_notifikasi_tugas")]

    def __str__(self) -> str:
        return f"{self.kode_trigger} {self.tugas_id}/{self.mahasiswa_id}"



# ====================================================================== sisa fitur grup WhatsApp (dihapus)
# Fitur forum/grup WhatsApp sudah dihapus. _lokasi_qr dipertahankan HANYA karena dirujuk migration lama
# 0003_grup_kelas_catatan_dosen (migration lama tetap harus bisa di-import).


def _lokasi_qr(instance, nama_file: str) -> str:
    return f"grup/{instance.kelas_id}/qr-grup{Path(nama_file).suffix.lower()}"
