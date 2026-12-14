from __future__ import annotations

from decimal import Decimal

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core import analitik, queries
from apps.core.decorators import peran_diperlukan
from apps.keuangan.models import TagihanUKT
from apps.master.models import SemesterAkademik, SkalaNilai

from . import krs as krs_svc
from . import studi
from .models import Krs

# Menu Administrasi (sub-menu bisa digeser di HP).
MENU = [
    ("dashboard", "Dashboard"),
    ("krs", "KRS"),
    ("hasil-studi", "Hasil Studi"),
    ("progres", "Progres Studi"),
    ("presensi", "Presensi"),
    ("keuangan", "Keuangan"),
]
SKALA_IPS = Decimal("4.00")


def _insight(ips: list[dict]) -> str | None:
    """Kalimat evaluasi singkat dari dua semester terakhir."""
    if len(ips) < 2:
        return None
    akhir, sebelum = ips[-1], ips[-2]
    selisih = (akhir["ips"] or 0) - (sebelum["ips"] or 0)
    if selisih > 0:
        arah = f"naik {selisih:.2f}"
    elif selisih < 0:
        arah = f"turun {abs(selisih):.2f}"
    else:
        arah = "sama"
    return f"IPS semester terakhir {arah} dibanding semester sebelumnya ({sebelum['ips']} → {akhir['ips']})."


@peran_diperlukan("mahasiswa")
def dashboard(request):
    mhs = request.user.mahasiswa
    semester = SemesterAkademik.aktif()
    ips = queries.ips_per_semester(mhs.id)

    # Tinggi batang dalam persen terhadap skala tetap 0-4 (baseline selalu 0, bukan nilai terkecil).
    for baris in ips:
        baris["tinggi"] = float((baris["ips"] or 0) / SKALA_IPS * 100)

    # Tabel distribusi huruf: baris = semester, kolom = huruf (urut dari skala).
    huruf_urut = list(SkalaNilai.objects.values_list("huruf", flat=True))
    distribusi: dict[str, dict[str, int]] = {}
    for d in queries.distribusi_huruf(mhs.id):
        distribusi.setdefault(d["semester_kode"], {})[d["huruf"]] = d["jumlah"]
    tabel_distribusi = [
        {"semester_kode": kode, "label": studi.label_semester(kode), "jumlah": [isi.get(h, 0) for h in huruf_urut]}
        for kode, isi in sorted(distribusi.items())
    ]
    # Versi ditransposisi untuk kartu samping yang sempit: baris = huruf, kolom = semester.
    distribusi_huruf = {
        "semester": [{"tahun": t["semester_kode"][:4], "jenis": t["label"].split("(")[-1].rstrip(")")}
                     for t in tabel_distribusi],
        "baris": [{"huruf": h, "jumlah": [t["jumlah"][i] for t in tabel_distribusi],
                   "total": sum(t["jumlah"][i] for t in tabel_distribusi)} for i, h in enumerate(huruf_urut)],
        "total": [sum(t["jumlah"]) for t in tabel_distribusi],
    }

    ips_akhir = ips[-1]["ips"] if ips else None
    ips_sebelum = ips[-2]["ips"] if len(ips) > 1 else None
    riwayat = studi.riwayat_ipk(mhs.id)
    akhir = riwayat[-1] if riwayat else None
    return render(
        request,
        "administrasi/dashboard.html",
        {
            "menu": MENU,
            "menu_aktif": "dashboard",
            "mhs": mhs,
            "semester": semester,
            "ringkasan": queries.ringkasan_mahasiswa(mhs.id),
            "registrasi": queries.status_registrasi(mhs.id, semester.id) if semester else None,
            "ips": ips,
            "ips_akhir": ips_akhir,
            "ips_delta": (ips_akhir - ips_sebelum) if ips_akhir is not None and ips_sebelum is not None else None,
            "insight": _insight(ips),
            "huruf_urut": huruf_urut,
            "tabel_distribusi": tabel_distribusi,
            "distribusi_huruf": distribusi_huruf,
            "riwayat": riwayat,
            "grafik_ips": studi.grafik_ipk(riwayat, "ips"),
            "ipk_akhir": akhir["ipk_berjalan"] if akhir else None,
            "peringatan_ipk": bool(akhir and akhir["zona_ipk"] == "PERINGATAN"),
            "peringatan_ips": bool(akhir and akhir["zona_ips"] == "PERINGATAN"),
            "batas_aman": studi.BATAS_AMAN_IPK,
        },
    )


@peran_diperlukan("mahasiswa")
def presensi(request):
    """Rekap kehadiran semester aktif + peringatan dini + line chart kehadiran kumulatif per mata kuliah.

    Sumber: v_peringatan_hadir (dibangun dari v_rekap_presensi) dan v_presensi_kumulatif (window function).
    """
    mhs = request.user.mahasiswa
    semester = SemesterAkademik.aktif()
    baris, grafik, tabel_grafik, pilih = [], None, [], None
    min_hadir = analitik.pengaturan_int("min_hadir_ujian_persen", 80)
    if semester:
        baris = sorted(analitik.peringatan_hadir(mhs.id, semester.id), key=lambda b: b["mk_kode"])
        if baris:
            try:
                pilih = int(request.GET.get("kelas", ""))
            except ValueError:
                pilih = None
            if pilih not in {b["kelas_id"] for b in baris}:
                pilih = min(baris, key=lambda b: b["persen_hadir"])["kelas_id"]  # bawaan: yang kehadirannya terendah
            nama = next(b["mk_nama"] for b in baris if b["kelas_id"] == pilih)
            grafik = analitik.grafik_kehadiran(pilih, mhs.id, nama, min_hadir)
            if grafik:
                tabel_grafik = grafik.pop("tabel")
    return render(request, "administrasi/presensi.html", {
        "menu": MENU,
        "menu_aktif": "presensi",
        "semester": semester,
        "ringkasan": queries.ringkasan_mahasiswa(mhs.id),
        "registrasi": queries.status_registrasi(mhs.id, semester.id) if semester else None,
        "baris": baris,
        "peringatan": [b for b in sorted(baris, key=lambda b: b["persen_hadir"]) if b["tingkat"] != "AMAN"],
        "pilih": pilih,
        "grafik": grafik,
        "tabel_grafik": tabel_grafik,
        "min_hadir": min_hadir,
    })


@peran_diperlukan("mahasiswa")
def progres(request):
    """Progres studi: SKS menuju syarat lulus, status tiap mata kuliah, rantai prasyarat (CTE rekursif)."""
    mhs = request.user.mahasiswa
    semester = SemesterAkademik.aktif()
    ringkasan = queries.ringkasan_mahasiswa(mhs.id) or {}
    target = analitik.pengaturan_int("sks_lulus", 144)
    max_sks = analitik.pengaturan_int("max_sks", 20)
    mk = analitik.progres_studi(mhs.id)
    status = {m["mk_kode"]: m for m in mk}

    sks_lulus = int(ringkasan.get("sks_lulus") or 0)
    sks_ambil = sum(m["sks"] for m in mk if m["status"] == "DIAMBIL")
    sisa = max(0, target - sks_lulus - sks_ambil)
    semester_ke = int(ringkasan.get("semester_ke") or 1)
    perkiraan = semester_ke + -(-sisa // max_sks)  # pembulatan ke atas

    paket: dict[int, list] = {}
    for m in mk:
        paket.setdefault(m["semester_paket"], []).append(m)

    # Rantai prasyarat hanya untuk mata kuliah yang belum diambil dan punya prasyarat.
    belum = [m["mk_kode"] for m in mk if m["status"] in ("BELUM", "ULANG")]
    rantai_raw = analitik.rantai_prasyarat(belum)
    rantai = []
    for kode, jalur_list in rantai_raw.items():
        for jalur in jalur_list:
            langkah = [{"kode": k, "nama": status.get(k, {}).get("mk_nama", k), "status": status.get(k, {}).get("status")}
                       for k in jalur]
            rantai.append({"tujuan": langkah[-1], "langkah": langkah[:-1],
                           "semester": status.get(kode, {}).get("semester_paket"),
                           "menunggu": any(x["status"] == "DIAMBIL" for x in langkah[:-1])})
    rantai.sort(key=lambda r: (r["semester"] or 99, -len(r["langkah"])))

    persen = lambda x: round(x / target * 100, 1) if target else 0  # noqa: E731
    return render(request, "administrasi/progres.html", {
        "menu": MENU,
        "menu_aktif": "progres",
        "semester": semester,
        "ringkasan": ringkasan,
        "registrasi": queries.status_registrasi(mhs.id, semester.id) if semester else None,
        "target": target, "max_sks": max_sks,
        "sks_lulus": sks_lulus, "sks_ambil": sks_ambil, "sisa": sisa, "perkiraan": perkiraan,
        "persen_lulus": persen(sks_lulus), "persen_ambil": persen(sks_ambil),
        "paket": sorted(paket.items()),
        "rantai": rantai,
    })


@peran_diperlukan("dosen")
def perwalian(request):
    """Mahasiswa bimbingan: tren IPS (LAG), IPK, MK bermasalah, UKT dan KRS semester yang sedang diisi."""
    dosen = request.user.dosen
    sem_krs = krs_svc.semester_krs()
    bimbingan = list(dosen.mahasiswa_bimbingan.filter(status="AKTIF").order_by("npm"))
    ids = [m.id for m in bimbingan]
    tren = analitik.tren_ips(ids)
    bermasalah = krs_svc.mk_bermasalah(ids)
    krs, ukt = {}, {}
    if sem_krs:
        krs = {k.mahasiswa_id: k for k in Krs.objects.filter(semester=sem_krs, mahasiswa__in=bimbingan)}
        ukt = {t.mahasiswa_id: t for t in TagihanUKT.objects.filter(semester=sem_krs, mahasiswa__in=bimbingan)}
    baris, grafik = [], {}
    for m in bimbingan:
        t = tren.get(m.id, [])
        akhir = t[-1] if t else None
        ips = [float(x["ips"]) for x in t if x["ips"] is not None]
        baris.append({
            "mhs": m, "tren": t, "ips": akhir["ips"] if akhir else None,
            "perubahan": akhir["perubahan"] if akhir else None,
            "ipk": akhir["ipk_berjalan"] if akhir else None,
            "spark": _spark(ips), "krs": krs.get(m.id), "ukt": ukt.get(m.id),
            "bermasalah": bermasalah.get(m.id, []),
            "turun": bool(akhir and akhir["perubahan"] is not None and akhir["perubahan"] <= Decimal("-0.30")),
        })
        if t:
            grafik[m.npm] = analitik.grafik_tren(m.nama, t)
    # KRS yang menunggu keputusan di atas, lalu penurunan IPS terbesar.
    baris.sort(key=lambda b: (not (b["krs"] and b["krs"].status == Krs.Status.DIAJUKAN), b["perubahan"] is None,
                              b["perubahan"] if b["perubahan"] is not None else 0))
    return render(request, "administrasi/perwalian.html", {
        "semester": sem_krs, "baris": baris, "grafik": grafik,
        "jumlah_turun": sum(1 for b in baris if b["turun"]),
        "jumlah_menunggu": sum(1 for b in baris if b["krs"] and b["krs"].status == Krs.Status.DIAJUKAN),
        "jumlah_bermasalah": sum(1 for b in baris if b["bermasalah"]),
    })


def _krs_wali(request, krs_id: int) -> Krs:
    krs = get_object_or_404(Krs.objects.select_related("mahasiswa", "semester"), pk=krs_id)
    if krs.mahasiswa.dosen_wali_id != request.user.dosen_id:
        raise Http404  # bukan bimbingannya: sembunyikan keberadaan KRS
    return krs


@peran_diperlukan("dosen")
def perwalian_krs(request, krs_id: int):
    """Periksa KRS satu mahasiswa bimbingan sebelum menyetujui atau meminta revisi."""
    krs = _krs_wali(request, krs_id)
    mhs = krs.mahasiswa
    tren = analitik.tren_ips([mhs.id]).get(mhs.id, [])
    return render(request, "administrasi/perwalian_krs.html", {
        "krs": krs, "mhs": mhs, "detail": krs_svc.detail_krs(krs),
        "ringkasan": queries.ringkasan_mahasiswa(mhs.id),
        "registrasi": queries.status_registrasi(mhs.id, krs.semester_id),
        "tren": tren, "khs_akhir": tren[-1] if tren else None,
        "bermasalah": krs_svc.mk_bermasalah([mhs.id]).get(mhs.id, []),
        "max_sks": analitik.pengaturan_int("max_sks", 20),
    })


@peran_diperlukan("dosen")
@require_POST
def perwalian_putuskan(request, krs_id: int):
    krs = _krs_wali(request, krs_id)
    keputusan = request.POST.get("keputusan", "")
    catatan = request.POST.get("catatan", "").strip()[:500]
    try:
        krs_svc.putuskan(krs, request.user.dosen, keputusan, catatan)
    except krs_svc.KrsDitolak as err:
        messages.error(request, str(err))
        return redirect("administrasi:perwalian_krs", krs_id)
    if keputusan == Krs.Status.DISETUJUI:
        messages.success(request, f"KRS {krs.mahasiswa.nama} disetujui. Mahasiswa mendapat notifikasi.")
    else:
        messages.warning(request, f"KRS {krs.mahasiswa.nama} dikembalikan untuk revisi.")
    return redirect("administrasi:perwalian")


def _spark(data: list[float]) -> str:
    """Path SVG garis mini (92x28) untuk kolom Tren IPS; skala tetap 2-4 agar antarbaris sebanding."""
    if len(data) < 2:
        return ""
    lo, hi = min(min(data), 2.0), max(max(data), 4.0)
    x = lambda i: 4 + i * 84 / (len(data) - 1)  # noqa: E731
    y = lambda v: 24 - (v - lo) / (hi - lo or 1) * 20  # noqa: E731
    return "".join(("M" if i == 0 else "L") + f"{x(i):.1f} {y(v):.1f}" for i, v in enumerate(data))


@peran_diperlukan("mahasiswa")
def segera(request, fitur: str):
    """Menu yang belum dibangun tetap bisa diklik dan menjelaskan statusnya, bukan 404."""
    label = dict(MENU).get(fitur)
    if label is None or fitur == "dashboard":
        raise Http404
    return render(request, "administrasi/segera.html", {"menu": MENU, "menu_aktif": fitur, "label": label})


# ================================================================ tahap 3-5: KRS, hasil studi, keuangan
def _konteks_mhs(request, menu_aktif: str) -> dict:
    mhs = request.user.mahasiswa
    semester = SemesterAkademik.aktif()
    return {
        "menu": MENU, "menu_aktif": menu_aktif, "mhs": mhs, "semester": semester,
        "ringkasan": queries.ringkasan_mahasiswa(mhs.id),
        "registrasi": queries.status_registrasi(mhs.id, semester.id) if semester else None,
    }


@peran_diperlukan("mahasiswa")
def krs(request):
    """KRS semester berjalan (sudah disetujui) + pengisian KRS semester berikutnya."""
    konteks = _konteks_mhs(request, "krs")
    mhs, aktif = konteks["mhs"], konteks["semester"]
    if aktif:
        konteks["krs_aktif"] = Krs.objects.filter(mahasiswa=mhs, semester=aktif).first()
        if konteks["krs_aktif"]:
            konteks["detail_aktif"] = krs_svc.detail_krs(konteks["krs_aktif"])

    sem = krs_svc.semester_krs()
    if sem and aktif and sem.pk == aktif.pk:
        sem = None  # periode KRS semester aktif sudah tercakup di bagian atas
    konteks["sem_krs"] = sem
    if sem:
        krs_baru = Krs.objects.filter(mahasiswa=mhs, semester=sem).first()
        terbuka = krs_svc.periode_terbuka(sem)
        boleh = krs_svc.boleh_krs(mhs.id, sem.id)
        bisa_isi = terbuka and boleh and (krs_baru is None or krs_baru.status in (Krs.Status.DRAFT, Krs.Status.REVISI))
        konteks.update({
            "krs_baru": krs_baru, "terbuka": terbuka, "boleh_ukt": boleh, "bisa_isi": bisa_isi,
            "detail_baru": krs_svc.detail_krs(krs_baru) if krs_baru else [],
            "max_sks": analitik.pengaturan_int("max_sks", 20),
        })
        if bisa_isi:
            tawaran = krs_svc.kelas_ditawarkan(mhs, sem, krs_baru)
            if krs_baru and krs_baru.detail.exists():
                dipilih = set(krs_baru.detail.values_list("kelas_id", flat=True))
            else:
                dipilih = krs_svc.saran_paket(mhs, tawaran)
            for b in tawaran:
                b["dipilih"] = b["kelas_id"] in dipilih and b["bisa"]
            konteks["tawaran"] = tawaran
            konteks["paket_saran"] = krs_svc.semester_ke(mhs.id) + 1
    return render(request, "administrasi/krs.html", konteks)


@peran_diperlukan("mahasiswa")
@require_POST
def krs_ajukan(request):
    sem = krs_svc.semester_krs()
    if sem is None:
        raise Http404
    try:
        kelas_ids = [int(x) for x in request.POST.getlist("kelas")]
    except ValueError:
        kelas_ids = []
    try:
        hasil = krs_svc.ajukan(request.user.mahasiswa, sem, kelas_ids)
    except krs_svc.KrsDitolak as err:
        messages.error(request, f"KRS belum diajukan: {err}")
    else:
        messages.success(request, f"KRS {sem} diajukan ({hasil.total_sks} SKS). Menunggu persetujuan dosen wali.")
    return redirect("administrasi:krs")


@peran_diperlukan("mahasiswa")
@require_POST
def krs_tarik(request, krs_id: int):
    k = get_object_or_404(Krs, pk=krs_id, mahasiswa=request.user.mahasiswa)
    try:
        krs_svc.batalkan_pengajuan(k)
    except krs_svc.KrsDitolak as err:
        messages.error(request, str(err))
    else:
        messages.info(request, "Pengajuan ditarik. Pilihan kelas tetap tersimpan sebagai draf, silakan ubah lalu ajukan lagi.")
    return redirect("administrasi:krs")


@peran_diperlukan("mahasiswa", "dosen")
def krs_cetak(request, krs_id: int):
    """KRS siap cetak (A4). Mahasiswa: miliknya sendiri. Dosen: hanya mahasiswa bimbingannya."""
    k = get_object_or_404(Krs.objects.select_related("mahasiswa__prodi", "mahasiswa__dosen_wali", "semester",
                                                      "diputuskan_oleh"), pk=krs_id)
    if request.user.peran == "mahasiswa" and k.mahasiswa_id != request.user.mahasiswa_id:
        raise Http404
    if request.user.peran == "dosen" and k.mahasiswa.dosen_wali_id != request.user.dosen_id:
        raise Http404
    return render(request, "administrasi/cetak_krs.html", {"krs": k, "detail": krs_svc.detail_krs(k)})


@peran_diperlukan("mahasiswa")
def hasil_studi(request):
    """KHS per semester dengan label tren (v_khs_semester) + ringkasan transkrip."""
    konteks = _konteks_mhs(request, "hasil-studi")
    konteks["khs"] = studi.khs(konteks["mhs"].id)
    for x in konteks["khs"]:
        x["label_pilih"] = studi.label_semester(x["kode"], x["jenis"])
    kode_ada = [x["kode"] for x in konteks["khs"]]
    pilih = request.GET.get("semester", "")
    konteks["terpilih"] = pilih if pilih in kode_ada else (kode_ada[0] if kode_ada else None)
    konteks["transkrip"] = studi.transkrip(konteks["mhs"].id)
    konteks["skala"] = SkalaNilai.objects.all()
    return render(request, "administrasi/hasil_studi.html", konteks)


@peran_diperlukan("mahasiswa")
def transkrip_cetak(request):
    mhs = request.user.mahasiswa
    return render(request, "administrasi/cetak_transkrip.html", {
        "mhs": mhs, "transkrip": studi.transkrip(mhs.id), "ringkasan": queries.ringkasan_mahasiswa(mhs.id),
        "skala": SkalaNilai.objects.all(),
    })


@peran_diperlukan("mahasiswa")
def keuangan(request):
    konteks = _konteks_mhs(request, "keuangan")
    konteks["tagihan"] = studi.keuangan(konteks["mhs"].id)
    return render(request, "administrasi/keuangan.html", konteks)


@peran_diperlukan("mahasiswa")
def bukti_registrasi(request, tagihan_id: int):
    """BR-21: bukti registrasi hanya bila UKT Lunas dan KRS Disetujui (v_status_registrasi.boleh_cetak_bukti)."""
    mhs = request.user.mahasiswa
    data = next((x for x in studi.keuangan(mhs.id) if x["t"].pk == tagihan_id), None)
    if data is None:
        raise Http404
    if not data["boleh_cetak"]:
        messages.error(request, "Bukti registrasi tersedia setelah UKT lunas dan KRS disetujui dosen wali.")
        return redirect("administrasi:keuangan")
    k = Krs.objects.filter(mahasiswa=mhs, semester=data["t"].semester).first()
    return render(request, "administrasi/cetak_bukti.html", {"mhs": mhs, "data": data, "krs": k})


@peran_diperlukan("superadmin")
@require_POST
def periode_krs(request):
    """Superadmin membuka/menutup periode KRS semester berikutnya."""
    sem = get_object_or_404(SemesterAkademik, pk=request.POST.get("semester"))
    buka = request.POST.get("aksi") == "buka"
    krs_svc.atur_periode(sem, buka)
    if buka:
        messages.success(request, f"Periode KRS {sem} dibuka sampai {sem.krs_selesai:%d-%m-%Y}.")
    else:
        messages.info(request, f"Periode KRS {sem} ditutup.")
    return redirect("core:home")


# ================================================================ cetak per bagian (mahasiswa)
@peran_diperlukan("mahasiswa")
def cetak_ipk(request):
    """Riwayat IPS/IPK per semester + grafik garis (SVG statis) + zona aman IPK 3,00."""
    mhs = request.user.mahasiswa
    riwayat = studi.riwayat_ipk(mhs.id)
    return render(request, "administrasi/cetak_ipk.html", {
        "mhs": mhs, "riwayat": riwayat, "svg": studi.svg_ipk(riwayat) if riwayat else None,
        "ringkasan": queries.ringkasan_mahasiswa(mhs.id), "batas_aman": studi.BATAS_AMAN_IPK,
    })


@peran_diperlukan("mahasiswa")
def cetak_khs(request, kode: str):
    mhs = request.user.mahasiswa
    s = next((x for x in studi.khs(mhs.id) if x["kode"] == kode), None)
    if s is None:
        raise Http404
    return render(request, "administrasi/cetak_khs.html", {"mhs": mhs, "s": s, "label": studi.label_semester(kode),
                                                           "skala": SkalaNilai.objects.all()})


@peran_diperlukan("mahasiswa")
def cetak_nilai_tugas(request, kode: str):
    mhs = request.user.mahasiswa
    sem = get_object_or_404(SemesterAkademik, kode=kode)
    return render(request, "administrasi/cetak_tugas.html", {
        "mhs": mhs, "sem": sem, "label": studi.label_semester(kode, sem.jenis),
        "rekap": studi.nilai_tugas(mhs.id, kode),
    })
