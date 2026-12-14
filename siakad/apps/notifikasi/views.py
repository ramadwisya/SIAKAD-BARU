"""Halaman notifikasi (lonceng): tugas baru, pengingat tenggat, pengingat dari dosen."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Notifikasi


@login_required
def daftar(request):
    semua = Notifikasi.objects.filter(akun=request.user)
    filter_ = request.GET.get("f", "")
    if filter_ == "baru":
        semua = semua.filter(dibaca_at__isnull=True)
    halaman = Paginator(semua, 20).get_page(request.GET.get("hal"))
    return render(request, "notifikasi/daftar.html", {
        "halaman": halaman,
        "filter": filter_,
        "belum_dibaca": Notifikasi.objects.filter(akun=request.user, dibaca_at__isnull=True).count(),
    })


@login_required
def buka(request, pk: int):
    """Tandai dibaca lalu menuju tautannya. Hanya tautan internal yang diikuti (cegah open redirect)."""
    n = get_object_or_404(Notifikasi, pk=pk, akun=request.user)
    if n.dibaca_at is None:
        Notifikasi.objects.filter(pk=n.pk).update(dibaca_at=timezone.now())
    if n.tautan and url_has_allowed_host_and_scheme(n.tautan, allowed_hosts={request.get_host()},
                                                    require_https=request.is_secure()):
        return redirect(n.tautan)
    return redirect("notifikasi:daftar")


@login_required
@require_POST
def baca_semua(request):
    n = Notifikasi.objects.filter(akun=request.user, dibaca_at__isnull=True).update(dibaca_at=timezone.now())
    messages.success(request, f"{n} notifikasi ditandai sudah dibaca." if n else "Tidak ada notifikasi baru.")
    return redirect("notifikasi:daftar")
