"""Data master: referensi, orang (mahasiswa, dosen), dan kurikulum.

Hanya tiga peran: Superadmin (akun tanpa identitas), Dosen, Mahasiswa. Tugas admin akademik dan
keuangan dipegang Superadmin, sehingga tidak ada tabel staf.

Nama tabel ditulis eksplisit (db_table) agar sama persis dengan dokumen perancangan
dan dengan SQL di folder sql/mysql.
"""
from __future__ import annotations

from pathlib import Path

from django.db import models
from django.db.models import F, Q

# Sisa fitur grup WhatsApp kelas (sudah dihapus di migration 0005). Fungsi ini dipertahankan HANYA
# karena dirujuk migration lama 0004_tiga_peran (migration lama harus tetap bisa di-import).
def _lokasi_qr_grup(instance: "Kelas", nama_file: str) -> str:
    return f"grup/{instance.pk}/qr-grup{Path(nama_file).suffix.lower()}"


class Prodi(models.Model):
    kode = models.CharField(max_length=10, unique=True)
    nama = models.CharField(max_length=100)
    jenjang = models.CharField(max_length=10, default="S1")
    # Koordinator Program Studi (dulu tabel jabatan_dosen). Relasi melingkar prodi <-> dosen, jadi boleh NULL.
    kaprodi = models.ForeignKey("Dosen", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        db_table = "prodi"
        verbose_name_plural = "prodi"

    def __str__(self) -> str:
        return f"{self.jenjang} {self.nama}"


class SemesterAkademik(models.Model):
    class Jenis(models.TextChoices):
        GANJIL = "GANJIL", "Ganjil"
        GENAP = "GENAP", "Genap"
        ANTARA = "ANTARA", "Antara"

    kode = models.CharField(max_length=5, unique=True, help_text="Format TTTTJ, mis. 20261 = 2026/2027 Ganjil")
    tahun_ajaran = models.CharField(max_length=9, help_text="mis. 2026/2027")
    jenis = models.CharField(max_length=6, choices=Jenis.choices)
    tgl_mulai = models.DateField()
    tgl_selesai = models.DateField()
    krs_mulai = models.DateTimeField(null=True, blank=True)
    krs_selesai = models.DateTimeField(null=True, blank=True)
    # Hanya satu semester boleh aktif: dijaga oleh generated column + UNIQUE di sql/mysql/01_tabel.sql
    is_aktif = models.BooleanField(default=False)

    class Meta:
        db_table = "semester_akademik"
        ordering = ["kode"]
        verbose_name_plural = "semester akademik"
        constraints = [
            models.CheckConstraint(condition=Q(tgl_selesai__gt=F("tgl_mulai")), name="ck_semester_tanggal"),
        ]

    def __str__(self) -> str:
        return f"{self.tahun_ajaran} {self.get_jenis_display()}"

    @classmethod
    def aktif(cls) -> "SemesterAkademik | None":
        return cls.objects.filter(is_aktif=True).first()


class SkalaNilai(models.Model):
    huruf = models.CharField(max_length=2, primary_key=True)
    batas_bawah = models.DecimalField(max_digits=5, decimal_places=2)
    batas_atas = models.DecimalField(max_digits=5, decimal_places=2)
    bobot = models.DecimalField(max_digits=3, decimal_places=2)
    lulus = models.BooleanField(default=True)

    class Meta:
        db_table = "skala_nilai"
        ordering = ["-batas_bawah"]
        verbose_name_plural = "skala nilai"
        constraints = [
            models.CheckConstraint(
                condition=Q(batas_bawah__gte=0, batas_atas__lte=100, batas_atas__gte=F("batas_bawah")),
                name="ck_skala_rentang",
            ),
            models.CheckConstraint(condition=Q(bobot__gte=0, bobot__lte=4), name="ck_skala_bobot"),
        ]

    def __str__(self) -> str:
        return f"{self.huruf} ({self.bobot})"


class KelompokUKT(models.Model):
    golongan = models.PositiveSmallIntegerField(unique=True)
    nominal = models.DecimalField(max_digits=12, decimal_places=0)

    class Meta:
        db_table = "kelompok_ukt"
        ordering = ["golongan"]
        verbose_name = "kelompok UKT"
        verbose_name_plural = "kelompok UKT"
        constraints = [models.CheckConstraint(condition=Q(nominal__gt=0), name="ck_ukt_nominal")]

    def __str__(self) -> str:
        return f"Golongan {self.golongan}"


class PengaturanAkademik(models.Model):
    """Angka aturan akademik disimpan sebagai data, bukan ditulis di kode."""

    kunci = models.CharField(max_length=50, primary_key=True)
    nilai = models.CharField(max_length=100)
    keterangan = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "pengaturan_akademik"
        verbose_name_plural = "pengaturan akademik"

    def __str__(self) -> str:
        return f"{self.kunci} = {self.nilai}"

    @classmethod
    def ambil_int(cls, kunci: str, default: int) -> int:
        obj = cls.objects.filter(kunci=kunci).first()
        try:
            return int(obj.nilai) if obj else default
        except ValueError:
            return default


class Dosen(models.Model):
    nip = models.CharField(max_length=20, unique=True)
    nidn = models.CharField(max_length=20, blank=True)
    nama = models.CharField(max_length=100)
    gelar_depan = models.CharField(max_length=20, blank=True)
    gelar_belakang = models.CharField(max_length=40, blank=True)
    email = models.EmailField(unique=True)
    no_hp = models.CharField(max_length=20, blank=True)
    prodi = models.ForeignKey(Prodi, on_delete=models.PROTECT, related_name="dosen")
    is_aktif = models.BooleanField(default=True)

    class Meta:
        db_table = "dosen"
        ordering = ["nama"]
        verbose_name_plural = "dosen"
        constraints = [
            models.CheckConstraint(condition=Q(email__iendswith="@lecturer.upnjatim.ac.id"), name="ck_dosen_email"),
        ]

    def __str__(self) -> str:
        return self.nama_lengkap

    @property
    def nama_lengkap(self) -> str:
        depan = f"{self.gelar_depan} " if self.gelar_depan else ""
        belakang = f", {self.gelar_belakang}" if self.gelar_belakang else ""
        return f"{depan}{self.nama}{belakang}"


class Mahasiswa(models.Model):
    class JenisKelamin(models.TextChoices):
        L = "L", "Laki-laki"
        P = "P", "Perempuan"

    class Status(models.TextChoices):
        AKTIF = "AKTIF", "Aktif"
        CUTI = "CUTI", "Cuti"
        NONAKTIF = "NONAKTIF", "Nonaktif"
        LULUS = "LULUS", "Lulus"
        DO = "DO", "Drop out"

    npm = models.CharField(max_length=11, unique=True)
    nama = models.CharField(max_length=100)
    jenis_kelamin = models.CharField(max_length=1, choices=JenisKelamin.choices)
    tempat_lahir = models.CharField(max_length=60, blank=True)
    tanggal_lahir = models.DateField(null=True, blank=True)
    angkatan = models.PositiveSmallIntegerField()
    prodi = models.ForeignKey(Prodi, on_delete=models.PROTECT, related_name="mahasiswa")
    dosen_wali = models.ForeignKey(Dosen, on_delete=models.PROTECT, related_name="mahasiswa_bimbingan")
    kelompok_ukt = models.ForeignKey(KelompokUKT, on_delete=models.PROTECT, related_name="mahasiswa")
    email = models.EmailField(unique=True)
    no_hp = models.CharField(max_length=20, blank=True)
    alamat = models.TextField(blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.AKTIF)

    class Meta:
        db_table = "mahasiswa"
        ordering = ["npm"]
        verbose_name_plural = "mahasiswa"
        constraints = [
            models.CheckConstraint(
                condition=Q(email__iendswith="@student.upnjatim.ac.id"), name="ck_mahasiswa_email"
            ),
        ]
        indexes = [models.Index(fields=["angkatan", "status"], name="ix_mahasiswa_angkatan")]

    def __str__(self) -> str:
        return f"{self.npm} - {self.nama}"


class MataKuliah(models.Model):
    class Jenis(models.TextChoices):
        MKR = "MKR", "Mata Kuliah Reguler"
        MKU = "MKU", "Mata Kuliah Umum"

    kode = models.CharField(max_length=10, primary_key=True)
    nama = models.CharField(max_length=100)
    sks = models.PositiveSmallIntegerField()
    jenis = models.CharField(max_length=3, choices=Jenis.choices)
    semester_paket = models.PositiveSmallIntegerField()
    prodi = models.ForeignKey(
        Prodi, on_delete=models.PROTECT, null=True, blank=True, related_name="mata_kuliah",
        help_text="Kosong untuk MKU (berlaku lintas prodi)",
    )

    class Meta:
        db_table = "mata_kuliah"
        ordering = ["semester_paket", "kode"]
        verbose_name_plural = "mata kuliah"
        constraints = [
            models.CheckConstraint(condition=Q(sks__gte=1, sks__lte=6), name="ck_mk_sks"),
            models.CheckConstraint(condition=Q(semester_paket__gte=1, semester_paket__lte=14), name="ck_mk_paket"),
        ]

    def __str__(self) -> str:
        return f"{self.kode} {self.nama}"


class PrasyaratMK(models.Model):
    mata_kuliah = models.ForeignKey(MataKuliah, on_delete=models.CASCADE, related_name="prasyarat")
    prasyarat = models.ForeignKey(MataKuliah, on_delete=models.PROTECT, related_name="menjadi_prasyarat")
    nilai_minimal = models.ForeignKey(SkalaNilai, on_delete=models.PROTECT, db_column="nilai_minimal", default="D")

    class Meta:
        db_table = "prasyarat_mk"
        verbose_name = "prasyarat mata kuliah"
        verbose_name_plural = "prasyarat mata kuliah"
        constraints = [
            models.UniqueConstraint(fields=["mata_kuliah", "prasyarat"], name="uq_prasyarat"),
            models.CheckConstraint(condition=~Q(mata_kuliah=F("prasyarat")), name="ck_prasyarat_beda"),
        ]


class Kelas(models.Model):
    class Hari(models.IntegerChoices):
        SENIN = 1, "Senin"
        SELASA = 2, "Selasa"
        RABU = 3, "Rabu"
        KAMIS = 4, "Kamis"
        JUMAT = 5, "Jumat"
        SABTU = 6, "Sabtu"

    mata_kuliah = models.ForeignKey(MataKuliah, on_delete=models.PROTECT, related_name="kelas")
    semester = models.ForeignKey(SemesterAkademik, on_delete=models.PROTECT, related_name="kelas")
    kode_kelas = models.CharField(max_length=10)
    kuota = models.PositiveSmallIntegerField(default=50)
    hari = models.PositiveSmallIntegerField(choices=Hari.choices)
    jam_mulai = models.TimeField()
    jam_selesai = models.TimeField()
    ruang = models.CharField(max_length=20, blank=True)
    dosen = models.ManyToManyField(Dosen, through="KelasDosen", related_name="kelas_diampu")

    class Meta:
        db_table = "kelas"
        ordering = ["semester__kode", "hari", "jam_mulai"]
        verbose_name_plural = "kelas"
        constraints = [
            models.UniqueConstraint(fields=["mata_kuliah", "semester", "kode_kelas"], name="uq_kelas"),
            models.CheckConstraint(condition=Q(jam_selesai__gt=F("jam_mulai")), name="ck_kelas_jam"),
            models.CheckConstraint(condition=Q(kuota__gt=0), name="ck_kelas_kuota"),
        ]

    def __str__(self) -> str:
        return f"{self.mata_kuliah.nama} ({self.kode_kelas})"


class KelasDosen(models.Model):
    class Peran(models.TextChoices):
        KOORDINATOR = "KOORDINATOR", "Koordinator"
        ANGGOTA = "ANGGOTA", "Anggota"

    kelas = models.ForeignKey(Kelas, on_delete=models.CASCADE, related_name="pengampu")
    dosen = models.ForeignKey(Dosen, on_delete=models.PROTECT, related_name="pengampuan")
    peran = models.CharField(max_length=11, choices=Peran.choices, default=Peran.KOORDINATOR)

    class Meta:
        db_table = "kelas_dosen"
        verbose_name_plural = "kelas dosen"
        constraints = [models.UniqueConstraint(fields=["kelas", "dosen"], name="uq_kelas_dosen")]
