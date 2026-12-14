"""Login dengan NPM/NIP atau email kampus."""
from __future__ import annotations

from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from .models import Akun


def cari_akun(identitas: str) -> Akun | None:
    identitas = (identitas or "").strip()
    if not identitas:
        return None
    return (
        Akun.objects.select_related("mahasiswa", "dosen")
        .filter(Q(username=identitas) | Q(email__iexact=identitas))
        .first()
    )


class IdentitasBackend(ModelBackend):
    """Sama dengan ModelBackend, tetapi `username` boleh berisi NPM/NIP atau email."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        akun = cari_akun(username)
        if akun is None:
            # Samakan waktu respons agar tidak bisa menebak akun dari kecepatan balasan.
            Akun().set_password(password or "")
            return None
        if akun.check_password(password or "") and self.user_can_authenticate(akun):
            return akun
        return None
