from __future__ import annotations

from django.contrib.staticfiles import finders
from django.utils import timezone

LOGO_PRODI = "img/logo-prodi.png"  # logo Program Studi Sains Data (Figma Frame 1-4); jika tidak ada, dipakai logo SVG
LOGO_UPN = "img/logo-upn.png"      # logo UPN "Veteran" Jawa Timur; tampil di samping logo prodi


def _salam() -> str:
    jam = timezone.localtime().hour
    if 4 <= jam < 11:
        return "Selamat pagi"
    if 11 <= jam < 15:
        return "Selamat siang"
    if 15 <= jam < 18:
        return "Selamat sore"
    return "Selamat malam"


def navigasi(request) -> dict:
    """Data kecil yang dibutuhkan header/navigasi di semua halaman."""
    dasar = {
        "nav_logo_prodi": LOGO_PRODI if finders.find(LOGO_PRODI) else None,
        "nav_logo_upn": LOGO_UPN if finders.find(LOGO_UPN) else None,
        "nav_salam": _salam(),
    }
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {**dasar, "nav_peran": None}

    from apps.notifikasi.models import Notifikasi

    nama = request.resolver_match.namespace if request.resolver_match else ""
    return {
        **dasar,
        "nav_peran": user.peran,
        "nav_nama": user.nama_tampilan,
        "nav_modul": nama,  # dipakai untuk menandai menu aktif
        "nav_notif_belum_dibaca": Notifikasi.objects.filter(akun=user, dibaca_at__isnull=True).count(),
    }
