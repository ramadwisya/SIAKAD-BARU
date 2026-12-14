from __future__ import annotations

from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render

from .models import Pengumuman


def master_room(request):
    """Halaman publik: pengumuman jurusan, bisa dibaca tanpa login."""
    kategori = request.GET.get("kategori", "")
    cari = request.GET.get("q", "").strip()

    qs = Pengumuman.objects.tayang().filter(lingkup=Pengumuman.Lingkup.JURUSAN)
    if kategori in Pengumuman.Kategori.values:
        qs = qs.filter(kategori=kategori)
    if cari:
        qs = qs.filter(judul__icontains=cari)

    halaman = Paginator(qs, 10).get_page(request.GET.get("hal"))
    return render(
        request,
        "pengumuman/master_room.html",
        {
            "halaman": halaman,
            "kategori_aktif": kategori,
            "cari": cari,
            "pilihan_kategori": Pengumuman.Kategori.choices,
        },
    )


def detail(request, pk: int):
    pengumuman = get_object_or_404(Pengumuman.objects.tayang(), pk=pk, lingkup=Pengumuman.Lingkup.JURUSAN)
    return render(request, "pengumuman/detail.html", {"p": pengumuman})


def lampiran(request, pk: int):
    """Unduh lampiran sebagai file (Content-Disposition: attachment), bukan dibuka di tab browser.

    Tautan /media/... langsung membuat PDF/gambar hanya tampil di browser; view ini memaksa unduhan
    dan hanya melayani lampiran pengumuman jurusan yang sedang tayang (sama dengan halaman detail).
    """
    pengumuman = get_object_or_404(Pengumuman.objects.tayang(), pk=pk, lingkup=Pengumuman.Lingkup.JURUSAN)
    berkas = pengumuman.lampiran
    if not berkas or not berkas.storage.exists(berkas.name):
        raise Http404("Lampiran tidak ditemukan di server.")
    respon = FileResponse(berkas.open("rb"), as_attachment=True, filename=pengumuman.nama_lampiran)
    respon["X-Content-Type-Options"] = "nosniff"
    return respon
