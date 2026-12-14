from __future__ import annotations

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def peran_diperlukan(*peran: str):
    """Batasi view ke peran tertentu. Pengecekan terjadi di server, bukan hanya di UI."""

    def dekorator(view):
        @login_required
        @wraps(view)
        def bungkus(request, *args, **kwargs):
            if request.user.peran not in peran:
                raise PermissionDenied("Halaman ini tidak tersedia untuk peran kamu.")
            return view(request, *args, **kwargs)

        return bungkus

    return dekorator
