"""Akun pengguna dan token OTP.

Tiga peran: Superadmin (akun tanpa identitas), Dosen, Mahasiswa. Akun dibuat lebih dulu (pre-provisioned)
untuk setiap mahasiswa dan dosen, langsung aktif
dengan password awal masing-masing (apps.akun.services.password_awal). Tidak ada alur aktivasi;
OTP ke email kampus hanya dipakai untuk lupa password. Akun mahasiswa/dosen yang status akademiknya
tidak aktif dibuat dengan is_active = False.
"""
from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class AkunManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, username: str, email: str, password: str | None = None, **extra):
        if not username:
            raise ValueError("Username (NPM/NIP) wajib diisi")
        akun = self.model(username=username, email=self.normalize_email(email), **extra)
        if password:
            akun.set_password(password)
        else:
            akun.set_unusable_password()
        akun.save(using=self._db)
        return akun

    def create_superuser(self, username: str, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("is_active", True)
        return self.create_user(username, email, password, **extra)


class Akun(AbstractBaseUser, PermissionsMixin):
    class Peran(models.TextChoices):
        MAHASISWA = "mahasiswa", "Mahasiswa"
        DOSEN = "dosen", "Dosen"
        SUPERADMIN = "superadmin", "Superadmin"

    username = models.CharField("NPM/NIP", max_length=30, unique=True)
    email = models.EmailField(unique=True)
    # Paling banyak satu identitas terisi (dijaga CHECK di sql/mysql/01_tabel.sql). Tanpa identitas = Superadmin.
    mahasiswa = models.OneToOneField(
        "master.Mahasiswa", on_delete=models.PROTECT, null=True, blank=True, related_name="akun"
    )
    dosen = models.OneToOneField("master.Dosen", on_delete=models.PROTECT, null=True, blank=True, related_name="akun")

    is_active = models.BooleanField("aktif", default=False)
    is_staff = models.BooleanField("akses panel admin", default=False)
    diaktivasi_at = models.DateTimeField(null=True, blank=True)  # waktu akun mulai aktif
    gagal_login = models.PositiveSmallIntegerField(default=0)
    terkunci_sampai = models.DateTimeField(null=True, blank=True)
    dibuat_at = models.DateTimeField(auto_now_add=True)

    objects = AkunManager()

    USERNAME_FIELD = "username"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["email"]

    class Meta:
        db_table = "akun"
        verbose_name = "akun"
        verbose_name_plural = "akun"

    def __str__(self) -> str:
        return f"{self.username} ({self.get_peran_display()})"

    # ----- peran -----
    @property
    def peran(self) -> str:
        if self.mahasiswa_id:
            return self.Peran.MAHASISWA
        if self.dosen_id:
            return self.Peran.DOSEN
        return self.Peran.SUPERADMIN

    def get_peran_display(self) -> str:
        return self.Peran(self.peran).label

    @property
    def nama_tampilan(self) -> str:
        if self.mahasiswa_id:
            return self.mahasiswa.nama
        if self.dosen_id:
            return self.dosen.nama_lengkap
        return "Superadmin" if self.is_superuser else self.username

    @property
    def is_kaprodi(self) -> bool:
        if not self.dosen_id:
            return False
        return self.dosen.prodi.kaprodi_id == self.dosen_id

    @property
    def is_dosen_wali(self) -> bool:
        return bool(self.dosen_id) and self.dosen.mahasiswa_bimbingan.exists()

    # ----- penguncian login -----
    @property
    def sedang_terkunci(self) -> bool:
        return bool(self.terkunci_sampai and self.terkunci_sampai > timezone.now())


class OtpToken(models.Model):
    class Tujuan(models.TextChoices):
        RESET = "RESET", "Reset password"

    akun = models.ForeignKey(Akun, on_delete=models.CASCADE, related_name="otp")
    tujuan = models.CharField(max_length=8, choices=Tujuan.choices)
    kode_hash = models.CharField(max_length=128)
    kedaluwarsa = models.DateTimeField()
    percobaan = models.PositiveSmallIntegerField(default=0)
    dipakai_at = models.DateTimeField(null=True, blank=True)
    dibuat_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "otp_token"
        verbose_name = "token OTP"
        verbose_name_plural = "token OTP"
        indexes = [models.Index(fields=["akun", "tujuan", "dibuat_at"], name="ix_otp_akun")]

    @property
    def masih_berlaku(self) -> bool:
        return self.dipakai_at is None and self.kedaluwarsa > timezone.now()


class BlokirIp(models.Model):
    """Penghitung gagal login per alamat IP (proposal Subbab 2.1 dan 2.2.1).

    Gagal lebih dari LOGIN_MAKS_GAGAL kali dalam jendela 15 menit -> IP diblokir LOGIN_KUNCI_MENIT menit.
    Login berhasil mengatur ulang penghitung menjadi nol.
    """

    ip = models.GenericIPAddressField(unique=True)
    gagal = models.PositiveSmallIntegerField(default=0)
    gagal_terakhir = models.DateTimeField(null=True, blank=True)
    diblokir_sampai = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "blokir_ip"
        verbose_name = "blokir IP"
        verbose_name_plural = "blokir IP"

    def __str__(self) -> str:
        return f"{self.ip} ({self.gagal} gagal)"
