from __future__ import annotations

import smtplib

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .backends import cari_akun
from .forms import IdentitasForm, MasukForm, VerifikasiForm
from .models import Akun, OtpToken
from .services import (
    OtpError,
    catat_gagal_ip,
    catat_gagal_login,
    identitas_aktif,
    ip_diblokir_sampai,
    ip_klien,
    kirim_otp,
    reset_gagal_ip,
    reset_gagal_login,
    samarkan_email,
    selesaikan_otp,
    verifikasi_otp,
)

SESI_AKUN = "otp_akun_id"
SESI_TUJUAN = "otp_tujuan"

# Tidak ada alur aktivasi: setiap akun sudah aktif dengan password awalnya sendiri
# (lihat services.password_awal dan perintah `python manage.py password_akun`). OTP hanya untuk lupa password.
TEKS = {
    OtpToken.Tujuan.RESET: {
        "judul": "Lupa Password",
        "lead": "Masukkan NPM/NIP. Kode OTP untuk membuat password baru dikirim ke email kampus.",
        "sisi": "Buat password baru lewat kode OTP di email kampus. Password lama tidak perlu diingat.",
        "url_verifikasi": "akun:lupa_password_verifikasi",
        "url_mulai": "akun:lupa_password",
        "tombol": "Simpan password baru",
    },
}


def mulai(request, tujuan: str):
    """Langkah 1 lupa password: cocokkan NPM/NIP ke master data, kirim OTP."""
    if request.user.is_authenticated:
        return redirect("core:home")
    teks = TEKS[tujuan]
    form = IdentitasForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        akun = cari_akun(form.cleaned_data["identitas"])
        if akun is None or akun.peran == Akun.Peran.SUPERADMIN:
            form.add_error("identitas", "NPM/NIP tidak ditemukan di data kampus.")
        elif not akun.is_active or not identitas_aktif(akun):
            form.add_error("identitas", "Akun tidak aktif (status akademik tidak aktif). Hubungi Admin Akademik.")
        else:
            try:
                kirim_otp(akun, tujuan)
            except OtpError as err:
                form.add_error(None, str(err))
            except (smtplib.SMTPException, OSError):
                form.add_error(
                    None, "Email gagal dikirim. Pastikan Mailpit berjalan (lihat README), lalu coba lagi."
                )
            else:
                request.session[SESI_AKUN] = akun.pk
                request.session[SESI_TUJUAN] = tujuan
                messages.info(request, f"Kode OTP dikirim ke {samarkan_email(akun.email)}.")
                return redirect(teks["url_verifikasi"])

    return render(request, "akun/mulai.html", {"form": form, "teks": teks})


def verifikasi(request, tujuan: str):
    """Langkah 2: cek OTP, simpan password baru, lalu langsung masuk."""
    teks = TEKS[tujuan]
    akun_id = request.session.get(SESI_AKUN)
    if not akun_id or request.session.get(SESI_TUJUAN) != tujuan:
        return redirect(teks["url_mulai"])
    akun = Akun.objects.select_related("mahasiswa", "dosen").get(pk=akun_id)

    if request.method == "POST" and "kirim_ulang" in request.POST:
        try:
            kirim_otp(akun, tujuan)
            messages.info(request, f"Kode baru dikirim ke {samarkan_email(akun.email)}.")
        except OtpError as err:
            messages.error(request, str(err))
        except (smtplib.SMTPException, OSError):
            messages.error(request, "Email gagal dikirim. Pastikan Mailpit berjalan.")
        return redirect(teks["url_verifikasi"])

    form = VerifikasiForm(request.POST or None, akun=akun)
    if request.method == "POST" and form.is_valid():
        try:
            hasil = verifikasi_otp(akun, tujuan, form.cleaned_data["kode"])
        except OtpError as err:
            form.add_error("kode", str(err))
        else:
            akun = selesaikan_otp(hasil, form.cleaned_data["password1"])
            request.session.pop(SESI_AKUN, None)
            request.session.pop(SESI_TUJUAN, None)
            login(request, akun, backend="apps.akun.backends.IdentitasBackend")
            messages.success(request, f"Password baru tersimpan. Selamat datang, {akun.nama_tampilan}.")
            return redirect("core:home")

    return render(
        request,
        "akun/verifikasi.html",
        {"form": form, "teks": teks, "email_samar": samarkan_email(akun.email)},
    )


def masuk(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = MasukForm(request.POST or None)
    tujuan_berikut = request.POST.get("next") or request.GET.get("next") or ""

    if request.method == "POST" and form.is_valid():
        identitas = form.cleaned_data["identitas"]
        ip = ip_klien(request)
        blokir_ip = ip_diblokir_sampai(ip)
        akun = cari_akun(identitas) if not blokir_ip else None
        if blokir_ip:
            # Proposal 2.2.1 langkah 2: IP yang diblokir langsung ditolak sebelum email/password diperiksa.
            jam = timezone.localtime(blokir_ip).strftime("%H:%M")
            form.add_error(None, f"Perangkat Anda diblokir sementara karena terlalu banyak percobaan gagal. Coba lagi pukul {jam}.")
        elif akun is None:
            # Proposal 2.1: email/NPM/NIP yang tidak terdaftar ditolak dan diarahkan ke Admin Akademik.
            sampai = catat_gagal_ip(ip)
            form.add_error(None, _pesan_blokir(sampai) or "Akun tidak terdaftar. Hubungi Admin Akademik untuk pendaftaran akun.")
        elif akun.sedang_terkunci:
            jam = timezone.localtime(akun.terkunci_sampai).strftime("%H:%M")
            form.add_error(None, f"Akun dikunci sementara karena terlalu banyak percobaan gagal. Coba lagi pukul {jam}.")
        elif not akun.is_active or not identitas_aktif(akun):
            form.add_error(None, "Akun tidak aktif (status akademik tidak aktif). Hubungi Admin Akademik.")
        else:
            pengguna = authenticate(request, username=identitas, password=form.cleaned_data["password"])
            if pengguna is None:
                sampai = catat_gagal_ip(ip)
                catat_gagal_login(akun)
                akun.refresh_from_db(fields=["terkunci_sampai"])
                if sampai:
                    form.add_error(None, _pesan_blokir(sampai))
                elif akun.sedang_terkunci:
                    form.add_error(None, "Terlalu banyak percobaan gagal. Akun dikunci 15 menit.")
                else:
                    form.add_error(None, "Password salah.")
            else:
                reset_gagal_login(pengguna)
                reset_gagal_ip(ip)
                login(request, pengguna)
                if tujuan_berikut and url_has_allowed_host_and_scheme(
                    tujuan_berikut, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(tujuan_berikut)
                return redirect("core:home")

    return render(request, "akun/masuk.html", {"form": form, "next": tujuan_berikut})


def _pesan_blokir(sampai) -> str:
    if not sampai:
        return ""
    jam = timezone.localtime(sampai).strftime("%H:%M")
    return f"Terlalu banyak percobaan gagal. Perangkat Anda diblokir 15 menit, sampai pukul {jam}."


@require_POST
def keluar(request):
    logout(request)
    messages.info(request, "Kamu sudah keluar.")
    return redirect("pengumuman:master_room")
