"""Logika OTP dan penguncian login, dipisah dari view agar mudah diuji."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import PBKDF2PasswordHasher, check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Akun, BlokirIp, OtpToken

CFG = settings.SIAKAD


# ---------------------------------------------------------------- password awal
# Setiap akun langsung aktif dengan password awalnya sendiri (tanpa alur aktivasi).
PASSWORD_DEMO = "SiakadDemo#2026"  # password seragam akun demo (seed_data)
GRUP_DEMO = "Akun Demo"  # penanda akun demo untuk seed, bukan hak akses
ITERASI_AWAL = 20_000  # dinaikkan otomatis ke standar Django saat akun pertama kali login
_ALFABET = "abcdefghjkmnpqrstuvwxyz23456789"  # tanpa i, l, o, 0, 1 agar tidak tertukar saat diketik


def password_awal(username: str) -> str:
    """Password awal satu akun, format xxxx-xxxx, diturunkan dari HMAC-SHA256(SECRET_KEY, username).

    Tidak pernah disimpan sebagai teks: database hanya menyimpan hash-nya. Perintah
    `python manage.py password_akun` menghitungnya ulang untuk dibagikan, selama SECRET_KEY tidak berubah.
    """
    digest = hmac.new(settings.SECRET_KEY.encode(), f"siakad:password-awal:{username}".encode(),
                      hashlib.sha256).digest()
    n = int.from_bytes(digest, "big")
    huruf = []
    for _ in range(8):
        n, i = divmod(n, len(_ALFABET))
        huruf.append(_ALFABET[i])
    return f"{''.join(huruf[:4])}-{''.join(huruf[4:])}"


def hash_password_awal(password: str) -> str:
    """Hash PBKDF2 dengan iterasi rendah agar seed ratusan akun cepat (iterasi standar Django 5.2:
    1.000.000, sekitar 0,5 detik per akun). Saat login pertama, Django mendeteksi iterasinya berbeda
    lalu menyimpan ulang hash dengan iterasi standar."""
    hasher = PBKDF2PasswordHasher()
    return hasher.encode(password, hasher.salt(), iterations=ITERASI_AWAL)


def identitas_aktif(akun: Akun) -> bool:
    """Mahasiswa berstatus AKTIF, dosen aktif, atau Superadmin. Hanya akun seperti ini yang boleh login."""
    if akun.mahasiswa_id:
        return akun.mahasiswa.status == "AKTIF"
    if akun.dosen_id:
        return akun.dosen.is_aktif
    return True


class OtpError(Exception):
    """Kesalahan OTP yang pesannya aman ditampilkan ke pengguna."""


def samarkan_email(email: str) -> str:
    nama, _, domain = email.partition("@")
    if len(nama) <= 2:
        return f"{nama[0]}***@{domain}"
    return f"{nama[:2]}{'*' * (len(nama) - 2)}@{domain}"


def kirim_otp(akun: Akun, tujuan: str) -> None:
    """Buat OTP 6 digit, simpan hash-nya, lalu kirim ke email kampus akun."""
    batas = timezone.now() - timedelta(minutes=15)
    terkirim = OtpToken.objects.filter(akun=akun, tujuan=tujuan, dibuat_at__gte=batas).count()
    if terkirim >= CFG["OTP_MAKS_KIRIM_PER_15_MENIT"]:
        raise OtpError("Terlalu banyak permintaan kode. Coba lagi 15 menit lagi.")

    kode = f"{secrets.randbelow(1_000_000):06d}"
    with transaction.atomic():
        # Kode lama yang belum dipakai langsung dinonaktifkan.
        OtpToken.objects.filter(akun=akun, tujuan=tujuan, dipakai_at__isnull=True).update(
            kedaluwarsa=timezone.now()
        )
        OtpToken.objects.create(
            akun=akun,
            tujuan=tujuan,
            kode_hash=make_password(kode),
            kedaluwarsa=timezone.now() + timedelta(minutes=CFG["OTP_BERLAKU_MENIT"]),
        )

    konteks = {
        "nama": akun.nama_tampilan,
        "kode": kode,
        "menit": CFG["OTP_BERLAKU_MENIT"],
        "tujuan": OtpToken.Tujuan(tujuan).label.lower(),
    }
    send_mail(
        subject=f"[SIAKAD] Kode {konteks['tujuan']}: {kode}",
        message=render_to_string("email/otp.txt", konteks),
        from_email=None,
        recipient_list=[akun.email],
        html_message=render_to_string("email/otp.html", konteks),
    )


@dataclass
class HasilVerifikasi:
    akun: Akun
    token: OtpToken


def verifikasi_otp(akun: Akun, tujuan: str, kode: str) -> HasilVerifikasi:
    token = (
        OtpToken.objects.filter(akun=akun, tujuan=tujuan, dipakai_at__isnull=True)
        .order_by("-dibuat_at")
        .first()
    )
    if token is None or not token.masih_berlaku:
        raise OtpError("Kode sudah kedaluwarsa. Minta kode baru.")
    if token.percobaan >= CFG["OTP_MAKS_PERCOBAAN"]:
        raise OtpError("Kode salah terlalu banyak. Minta kode baru.")
    if not check_password((kode or "").strip(), token.kode_hash):
        OtpToken.objects.filter(pk=token.pk).update(percobaan=F("percobaan") + 1)
        sisa = CFG["OTP_MAKS_PERCOBAAN"] - token.percobaan - 1
        raise OtpError(f"Kode salah. Sisa percobaan: {max(sisa, 0)}.")
    return HasilVerifikasi(akun=akun, token=token)


def selesaikan_otp(hasil: HasilVerifikasi, password_baru: str) -> Akun:
    """Tandai OTP terpakai, simpan password, dan aktifkan akun (satu transaksi)."""
    akun = hasil.akun
    with transaction.atomic():
        OtpToken.objects.filter(pk=hasil.token.pk).update(dipakai_at=timezone.now())
        akun.set_password(password_baru)
        akun.is_active = True
        akun.gagal_login = 0
        akun.terkunci_sampai = None
        if akun.diaktivasi_at is None:
            akun.diaktivasi_at = timezone.now()
        akun.save(update_fields=["password", "is_active", "gagal_login", "terkunci_sampai", "diaktivasi_at"])
    return akun


def catat_gagal_login(akun: Akun) -> None:
    Akun.objects.filter(pk=akun.pk).update(gagal_login=F("gagal_login") + 1)
    akun.refresh_from_db(fields=["gagal_login"])
    if akun.gagal_login > CFG["LOGIN_MAKS_GAGAL"]:
        Akun.objects.filter(pk=akun.pk).update(
            gagal_login=0, terkunci_sampai=timezone.now() + timedelta(minutes=CFG["LOGIN_KUNCI_MENIT"])
        )


def reset_gagal_login(akun: Akun) -> None:
    if akun.gagal_login or akun.terkunci_sampai:
        Akun.objects.filter(pk=akun.pk).update(gagal_login=0, terkunci_sampai=None)


# ------------------------------------------------------------------ blokir IP (proposal 2.1 / 2.2.1)
def ip_klien(request) -> str:
    """Alamat IP pengirim. Sengaja tidak membaca X-Forwarded-For: header itu bisa dipalsukan
    bila aplikasi tidak berada di belakang proxy tepercaya."""
    return request.META.get("REMOTE_ADDR") or "0.0.0.0"


def ip_diblokir_sampai(ip: str):
    """Waktu akhir blokir bila IP sedang diblokir, selain itu None."""
    baris = BlokirIp.objects.filter(ip=ip, diblokir_sampai__gt=timezone.now()).values_list("diblokir_sampai", flat=True)
    return baris[0] if baris else None


def catat_gagal_ip(ip: str):
    """Tambah penghitung gagal IP. Mengembalikan waktu akhir blokir bila kegagalan ini memicu blokir."""
    sekarang = timezone.now()
    jendela = timedelta(minutes=CFG["LOGIN_KUNCI_MENIT"])
    with transaction.atomic():
        catatan, _ = BlokirIp.objects.select_for_update().get_or_create(ip=ip)
        # Kegagalan lama (di luar jendela 15 menit) tidak ikut dihitung.
        if catatan.gagal_terakhir and sekarang - catatan.gagal_terakhir > jendela:
            catatan.gagal = 0
        catatan.gagal += 1
        catatan.gagal_terakhir = sekarang
        if catatan.gagal > CFG["LOGIN_MAKS_GAGAL"]:
            catatan.diblokir_sampai = sekarang + jendela
            catatan.gagal = 0
        catatan.save()
    return catatan.diblokir_sampai if catatan.diblokir_sampai and catatan.diblokir_sampai > sekarang else None


def reset_gagal_ip(ip: str) -> None:
    BlokirIp.objects.filter(ip=ip).update(gagal=0, gagal_terakhir=None, diblokir_sampai=None)
