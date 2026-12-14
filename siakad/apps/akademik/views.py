from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import DatabaseError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Count, Prefetch, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.administrasi import krs as krs_svc
from apps.administrasi.models import Krs
from apps.core.decorators import peran_diperlukan
from apps.notifikasi.models import Notifikasi
from apps.master.models import Kelas, KelasDosen, SemesterAkademik, SkalaNilai

from . import services
from . import tugas as tugas_svc
from .forms import KelasForm, MateriForm, PengumpulanForm, TopikForm, TugasForm
from .models import JUMLAH_PERTEMUAN, Materi, PengumpulanTugas, Pertemuan, Presensi, Topik, Tugas

TAB_PESERTA = [("materi", "Materi"), ("presensi", "Presensi"), ("peserta", "Peserta"), ("tugas", "Tugas")]
TAB_PENGAMPU = [("presensi", "Presensi"), ("materi", "Materi"), ("peserta", "Peserta"), ("tugas", "Tugas"),
                ("nilai", "Nilai")]
TAB_SEGERA = {"nilai"}  # dibangun setelah presentasi


@peran_diperlukan("mahasiswa", "dosen")
def beranda(request):
    """Beranda Akademik: Deadline Tracker (mahasiswa) atau tugas perlu dinilai (dosen), lalu kartu kelas."""
    semester = SemesterAkademik.aktif()
    kelas = Kelas.objects.none()
    if semester:
        if request.user.peran == "mahasiswa":
            kelas = Kelas.objects.filter(
                semester=semester,
                peserta__krs__mahasiswa=request.user.mahasiswa,
                peserta__krs__status=Krs.Status.DISETUJUI,
            )
        else:
            kelas = Kelas.objects.filter(semester=semester, pengampu__dosen=request.user.dosen).annotate(
                jumlah_peserta=Count("peserta", filter=Q(peserta__krs__status=Krs.Status.DISETUJUI), distinct=True)
            )
        kelas = kelas.select_related("mata_kuliah").prefetch_related("dosen").order_by("hari", "jam_mulai")

    filter_jenis = request.GET.get("jenis", "")
    if filter_jenis in {"MKR", "MKU"}:
        kelas = kelas.filter(mata_kuliah__jenis=filter_jenis)

    daftar = list(kelas)
    konteks = {"semester": semester, "daftar_kelas": daftar, "filter_jenis": filter_jenis}
    if request.user.peran == "dosen":
        depan = [s for s in _semester_buka_kelas() if not semester or s.pk != semester.pk]
        konteks["kelas_depan"] = list(
            Kelas.objects.filter(semester__in=depan, pengampu__dosen=request.user.dosen)
            .select_related("mata_kuliah", "semester").order_by("semester__kode", "hari", "jam_mulai"))
    if semester and request.user.peran == "mahasiswa":
        rekap = {r["kelas_id"]: r for r in services.rekap_presensi(
            mahasiswa_id=request.user.mahasiswa_id, semester_id=semester.id)}
        tracker = tugas_svc.deadline_tracker(request.user.mahasiswa_id, semester.id)
        if filter_jenis:
            id_tampil = {k.id for k in daftar}
            tracker["item"] = [t for t in tracker["item"] if t["kelas_id"] in id_tampil]
        menunggu_per_kelas: dict[int, int] = {}
        for t in tracker["item"]:
            menunggu_per_kelas[t["kelas_id"]] = menunggu_per_kelas.get(t["kelas_id"], 0) + 1
        for k in daftar:
            k.rekap = rekap.get(k.id)
            k.tugas_menunggu = menunggu_per_kelas.get(k.id, 0)
        konteks["tracker"] = tracker
    elif semester:
        konteks["perlu_dinilai"] = list(
            Tugas.objects.filter(kelas__in=daftar)
            .annotate(n=Count("pengumpulan", filter=Q(pengumpulan__nilai__isnull=True)))
            .filter(n__gt=0).select_related("kelas__mata_kuliah").order_by("tenggat")
        )
    return render(request, "akademik/beranda.html", konteks)


@peran_diperlukan("mahasiswa", "dosen")
def kelas(request, pk: int, tab: str | None = None):
    """Halaman satu kelas. Isi tab berbeda untuk pengampu (dosen) dan peserta (mahasiswa)."""
    kls, peran = services.akses_kelas(request.user, pk)
    daftar_tab = TAB_PENGAMPU if peran == services.PERAN_PENGAMPU else TAB_PESERTA
    tab = tab or daftar_tab[0][0]
    if tab not in dict(daftar_tab):
        raise Http404
    return _render_kelas(request, kls, peran, tab)


def _render_kelas(request, kls: Kelas, peran: str, tab: str, form_materi: MateriForm | None = None,
                  form_tugas: TugasForm | None = None, kode_http: int = 200):
    pengampu = peran == services.PERAN_PENGAMPU
    daftar_tab = TAB_PENGAMPU if pengampu else TAB_PESERTA

    hari_ini = timezone.localdate()
    pertemuan = services.pastikan_pertemuan(kls)
    peserta = services.peserta_kelas(kls.id)
    konteks = {
        "koordinator": pengampu and KelasDosen.objects.filter(
            kelas=kls, dosen_id=request.user.dosen_id, peran=KelasDosen.Peran.KOORDINATOR).exists(),
        "kelas": kls,
        "pengampu": pengampu,
        "tabs": daftar_tab,
        "tab": tab,
        "segera": tab in TAB_SEGERA,
        "pertemuan": pertemuan,
        "jumlah_pertemuan": JUMLAH_PERTEMUAN,
        "selesai": sum(1 for p in pertemuan if p.status == Pertemuan.Status.SELESAI),
        "jumlah_peserta": len(peserta),
        "hari_ini": hari_ini,
    }
    if not pengampu:
        rekap = services.rekap_presensi(kelas_id=kls.id, mahasiswa_id=request.user.mahasiswa_id)
        konteks["rekap_saya"] = rekap[0] if rekap else None

    if tab == "materi":
        konteks["topik"] = Topik.objects.filter(kelas=kls).prefetch_related(
            Prefetch("materi", queryset=Materi.objects.order_by("dibuat_at"))
        )
        if pengampu:
            konteks["form_topik"] = TopikForm(prefix="topik")
            konteks["form_materi"] = form_materi or MateriForm(prefix="materi", kelas=kls)
            konteks["buka_form_materi"] = form_materi is not None

    elif tab == "presensi" and pengampu:
        ke = _angka(request.GET.get("p"), services.pertemuan_bawaan(pertemuan, hari_ini))
        pt = next((p for p in pertemuan if p.pertemuan_ke == ke), pertemuan[0])
        tercatat = dict(Presensi.objects.filter(pertemuan=pt).values_list("mahasiswa_id", "status"))
        for p in peserta:
            p["status"] = tercatat.get(p["mahasiswa_id"], "H")  # belum dicatat -> usulan Hadir
            p["tercatat"] = p["mahasiswa_id"] in tercatat
        konteks.update({
            "pt": pt,
            "peserta": peserta,
            "boleh_isi": pt.tanggal <= hari_ini,
            "pilihan_status": Presensi.Status.choices,
        })

    elif tab == "presensi":
        milik_saya = dict(Presensi.objects.filter(pertemuan__kelas=kls, mahasiswa_id=request.user.mahasiswa_id)
                          .values_list("pertemuan_id", "status"))
        konteks["grid"] = [
            {"p": p, "status": milik_saya.get(p.id, "A" if p.status == Pertemuan.Status.SELESAI else "")}
            for p in pertemuan
        ]

    elif tab == "tugas" and pengampu:
        konteks["daftar_tugas"] = tugas_svc.ringkasan_kelas(kls)
        konteks["form_tugas"] = form_tugas or TugasForm(prefix="tugas")
        konteks["buka_form_tugas"] = form_tugas is not None or not konteks["daftar_tugas"]
        konteks["sekarang"] = timezone.now()

    elif tab == "tugas":
        konteks["tugas_saya"] = tugas_svc.status_tugas(request.user.mahasiswa_id, kelas_id=kls.id)

    elif tab == "peserta":
        if pengampu:
            rekap = {r["mahasiswa_id"]: r for r in services.rekap_presensi(kelas_id=kls.id)}
            for p in peserta:
                p["rekap"] = rekap.get(p["mahasiswa_id"])
        konteks["peserta"] = peserta

    return render(request, "akademik/kelas.html", konteks, status=kode_http)


def _angka(nilai: str | None, bawaan: int) -> int:
    try:
        n = int(nilai)
    except (TypeError, ValueError):
        return bawaan
    return n if 1 <= n <= JUMLAH_PERTEMUAN else bawaan


def _url_tab(pk: int, tab: str, query: str = "") -> str:
    return reverse("akademik:kelas_tab", args=[pk, tab]) + query


def _wajib_pengampu(request, pk: int) -> Kelas:
    kls, peran = services.akses_kelas(request.user, pk)
    if peran != services.PERAN_PENGAMPU:
        raise Http404
    return kls


# ---------------------------------------------------------------- aksi dosen
@peran_diperlukan("dosen")
@require_POST
def presensi_simpan(request, pk: int, ke: int):
    kls = _wajib_pengampu(request, pk)
    pt = get_object_or_404(Pertemuan, kelas=kls, pertemuan_ke=ke)
    status = {}
    for kunci, nilai in request.POST.items():
        if kunci.startswith("status_"):
            try:
                status[int(kunci.removeprefix("status_"))] = nilai
            except ValueError:
                continue
    try:
        baru, diubah = services.simpan_presensi(pt.id, request.user.dosen, status, request.POST.get("topik", ""))
    except services.PresensiTidakValid as e:
        messages.error(request, str(e))
    except DatabaseError as e:  # mis. ditolak trigger trg_presensi_bi
        messages.error(request, f"Presensi ditolak database: {e.args[-1] if e.args else e}")
    else:
        rincian = f"{baru} baru" + (f", {diubah} diubah (tercatat di audit log)" if diubah else "")
        messages.success(request, f"Presensi pertemuan {ke} tersimpan: {rincian}.")
    return redirect(_url_tab(pk, "presensi", f"?p={ke}"))


@peran_diperlukan("dosen")
@require_POST
def topik_tambah(request, pk: int):
    kls = _wajib_pengampu(request, pk)
    form = TopikForm(request.POST, prefix="topik")
    if form.is_valid():
        t = services.tambah_topik(kls, form.cleaned_data["judul"])
        messages.success(request, f"Topik \"{t.judul}\" ditambahkan.")
    else:
        messages.error(request, "Judul topik wajib diisi (maks. 150 karakter).")
    return redirect(_url_tab(pk, "materi"))


@peran_diperlukan("dosen")
@require_POST
def materi_tambah(request, pk: int):
    kls = _wajib_pengampu(request, pk)
    form = MateriForm(request.POST, request.FILES, prefix="materi", kelas=kls)
    if form.is_valid():
        materi = form.save(commit=False)
        materi.diunggah_oleh = request.user.dosen
        materi.save()
        messages.success(request, f"Materi \"{materi.judul}\" ditambahkan.")
        return redirect(_url_tab(pk, "materi"))
    # Form gagal: tampilkan ulang tab Materi dengan pesan galat di field yang salah.
    messages.error(request, "Materi belum tersimpan. Periksa isian yang ditandai.")
    return _render_kelas(request, kls, services.PERAN_PENGAMPU, "materi", form_materi=form, kode_http=400)


@peran_diperlukan("dosen")
@require_POST
def materi_hapus(request, pk: int, materi_id: int):
    kls = _wajib_pengampu(request, pk)
    materi = get_object_or_404(Materi, pk=materi_id, topik__kelas=kls)
    judul = materi.judul
    if materi.file:
        materi.file.delete(save=False)
    materi.delete()
    messages.success(request, f"Materi \"{judul}\" dihapus.")
    return redirect(_url_tab(pk, "materi"))


# ---------------------------------------------------------------- unduh (peserta + pengampu)
@peran_diperlukan("mahasiswa", "dosen")
def materi_unduh(request, pk: int, materi_id: int):
    """File materi dilayani lewat view ini (bukan /media/) agar hanya peserta dan pengampu yang bisa mengunduh."""
    kls, _ = services.akses_kelas(request.user, pk)
    materi = get_object_or_404(Materi, pk=materi_id, topik__kelas=kls, tipe=Materi.Tipe.FILE)
    if not materi.file or not materi.file.storage.exists(materi.file.name):
        raise Http404("File materi tidak ditemukan di server.")
    return FileResponse(materi.file.open("rb"), as_attachment=True, filename=materi.nama_file)


# ================================================================ tahap 2: tugas
def _tugas_dengan_akses(request, tugas_id: int) -> tuple[Tugas, str]:
    """Tugas + peran pengguna di kelasnya. Bukan pengampu/peserta -> 404 (sama seperti halaman kelas)."""
    tugas = get_object_or_404(Tugas.objects.select_related("kelas__mata_kuliah", "kelas__semester"), pk=tugas_id)
    _, peran = services.akses_kelas(request.user, tugas.kelas_id)
    return tugas, peran


@peran_diperlukan("dosen")
@require_POST
def tugas_tambah(request, pk: int):
    kls = _wajib_pengampu(request, pk)
    form = TugasForm(request.POST, request.FILES, prefix="tugas")
    if not form.is_valid():
        messages.error(request, "Tugas belum tersimpan. Periksa isian yang ditandai.")
        return _render_kelas(request, kls, services.PERAN_PENGAMPU, "tugas", form_tugas=form, kode_http=400)
    tugas = form.save(commit=False)
    tugas.kelas = kls
    tugas.dibuat_oleh = request.user.dosen
    try:
        tugas.save()  # trg_tugas_ai -> sp_notifikasi_tugas(TUGAS_BARU)
    except DatabaseError as err:
        if tugas.lampiran:
            tugas.lampiran.storage.delete(tugas.lampiran.name)
        messages.error(request, f"Tugas ditolak database: {tugas_svc.pesan_db(err)}")
        return redirect(_url_tab(pk, "tugas"))
    n = tugas_svc.jumlah_notifikasi_baru(tugas)
    messages.success(request, f"Tugas \"{tugas.judul}\" diterbitkan. Notifikasi terkirim ke {n} mahasiswa.")
    return redirect("akademik:tugas_detail", tugas.pk)


@peran_diperlukan("mahasiswa", "dosen")
def tugas_detail(request, tugas_id: int, form_kumpul: PengumpulanForm | None = None, kode_http: int = 200):
    tugas, peran = _tugas_dengan_akses(request, tugas_id)
    kls = tugas.kelas
    konteks = {"tugas": tugas, "kelas": kls, "pengampu": peran == services.PERAN_PENGAMPU,
               "sekarang": timezone.now()}

    if peran == services.PERAN_PENGAMPU:
        kumpul = {p.mahasiswa_id: p for p in PengumpulanTugas.objects.filter(tugas=tugas)}
        baris = services.peserta_kelas(kls.id)
        for b in baris:
            b["p"] = kumpul.get(b["mahasiswa_id"])
        konteks.update({
            "baris": baris,
            "n_kumpul": len(kumpul),
            "n_dinilai": sum(1 for p in kumpul.values() if p.nilai is not None),
            "n_terlambat": sum(1 for p in kumpul.values() if p.terlambat),
            "n_notifikasi": tugas_svc.jumlah_notifikasi_baru(tugas),
            "skala": SkalaNilai.objects.all(),
        })
    else:
        status = next((b for b in tugas_svc.status_tugas(request.user.mahasiswa_id, kelas_id=kls.id)
                       if b["tugas_id"] == tugas.pk), None)
        konteks.update({
            "status": status,
            "pengumpulan": PengumpulanTugas.objects.filter(tugas=tugas, mahasiswa_id=request.user.mahasiswa_id).first(),
            "form_kumpul": form_kumpul or PengumpulanForm(),
        })
        # Notifikasi tentang tugas ini dianggap sudah dibaca begitu halamannya dibuka.
        Notifikasi.objects.filter(akun=request.user, tautan=request.path, dibaca_at__isnull=True).update(
            dibaca_at=timezone.now())
    return render(request, "akademik/tugas_detail.html", konteks, status=kode_http)


@peran_diperlukan("mahasiswa")
@require_POST
def tugas_kumpul(request, tugas_id: int):
    tugas, peran = _tugas_dengan_akses(request, tugas_id)
    if peran != services.PERAN_PESERTA:
        raise Http404
    form = PengumpulanForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, "Jawaban belum terkirim. Periksa isian yang ditandai.")
        return tugas_detail(request, tugas_id, form_kumpul=form, kode_http=400)
    try:
        p = tugas_svc.kumpulkan(tugas, request.user.mahasiswa, form.cleaned_data["file"], form.cleaned_data["catatan"])
    except tugas_svc.TugasDitolak as err:
        messages.error(request, str(err))
    else:
        waktu = timezone.localtime(p.dikumpulkan_at).strftime("%d-%m-%Y %H.%M")
        if p.terlambat:
            messages.warning(request, f"Jawaban terkirim {waktu} WIB dan ditandai Terlambat.")
        else:
            messages.success(request, f"Jawaban terkirim {waktu} WIB. Kamu masih bisa menggantinya sebelum tenggat.")
    return redirect("akademik:tugas_detail", tugas_id)


def _baca_nilai(teks: str) -> Decimal | None:
    teks = (teks or "").strip().replace(",", ".")
    if not teks:
        return None
    try:
        nilai = Decimal(teks).quantize(Decimal("0.01"))
    except InvalidOperation as err:
        raise ValueError(teks) from err
    if not Decimal(0) <= nilai <= Decimal(100):
        raise ValueError(teks)
    return nilai


@peran_diperlukan("dosen")
@require_POST
def tugas_nilai(request, tugas_id: int):
    tugas, peran = _tugas_dengan_akses(request, tugas_id)
    if peran != services.PERAN_PENGAMPU:
        raise Http404
    nilai: dict[int, Decimal | None] = {}
    catatan: dict[int, str] = {}
    salah: list[str] = []
    for kunci, teks in request.POST.items():
        if kunci.startswith("catatan_"):
            try:
                catatan[int(kunci.removeprefix("catatan_"))] = teks[:1000]
            except ValueError:
                pass
            continue
        if not kunci.startswith("nilai_"):
            continue
        try:
            nilai[int(kunci.removeprefix("nilai_"))] = _baca_nilai(teks)
        except ValueError:
            salah.append(teks)
    if salah:
        messages.error(request, f"Nilai harus angka 0-100. Periksa: {', '.join(salah[:5])}. Tidak ada yang disimpan.")
        return redirect("akademik:tugas_detail", tugas_id)
    try:
        n = tugas_svc.simpan_nilai(tugas, request.user.dosen, nilai, catatan)
    except tugas_svc.TugasDitolak as err:
        messages.error(request, f"Nilai ditolak database: {err}")
    else:
        messages.success(request, f"{n} nilai/catatan tersimpan. Mahasiswa mendapat notifikasi."
                         if n else "Tidak ada nilai atau catatan yang berubah.")
    return redirect("akademik:tugas_detail", tugas_id)


@peran_diperlukan("dosen")
@require_POST
def tugas_hapus(request, tugas_id: int):
    tugas, peran = _tugas_dengan_akses(request, tugas_id)
    if peran != services.PERAN_PENGAMPU:
        raise Http404
    if tugas.pengumpulan.exists():
        messages.error(request, "Tugas yang sudah ada pengumpulannya tidak dapat dihapus.")
        return redirect("akademik:tugas_detail", tugas_id)
    judul, kelas_id = tugas.judul, tugas.kelas_id
    if tugas.lampiran:
        tugas.lampiran.delete(save=False)
    tugas.delete()
    messages.success(request, f"Tugas \"{judul}\" dihapus.")
    return redirect(_url_tab(kelas_id, "tugas"))


@peran_diperlukan("dosen")
@require_POST
def tugas_rekap(request, pk: int):
    """Rata-rata nilai tugas -> komponen TUGAS (30%) di nilai_komponen, lewat sp_rekap_nilai_tugas."""
    kls = _wajib_pengampu(request, pk)
    try:
        n = tugas_svc.rekap_nilai(kls, request.user.dosen)
    except tugas_svc.TugasDitolak as err:
        messages.error(request, f"Rekap ditolak: {err}")
    else:
        messages.success(request, f"Nilai komponen Tugas untuk {n} mahasiswa diperbarui. Nilai akhir dihitung ulang otomatis.")
    return redirect(_url_tab(pk, "tugas"))


@peran_diperlukan("mahasiswa", "dosen")
def tugas_lampiran(request, tugas_id: int):
    tugas, _ = _tugas_dengan_akses(request, tugas_id)
    if not tugas.lampiran or not tugas.lampiran.storage.exists(tugas.lampiran.name):
        raise Http404("Lampiran tidak ditemukan di server.")
    return FileResponse(tugas.lampiran.open("rb"), as_attachment=True, filename=tugas.nama_lampiran)


@peran_diperlukan("mahasiswa", "dosen")
def pengumpulan_unduh(request, pengumpulan_id: int):
    """Jawaban hanya bisa diunduh pemiliknya dan pengampu kelas."""
    p = get_object_or_404(PengumpulanTugas.objects.select_related("tugas"), pk=pengumpulan_id)
    _, peran = services.akses_kelas(request.user, p.tugas.kelas_id)
    if peran == services.PERAN_PESERTA and p.mahasiswa_id != request.user.mahasiswa_id:
        raise Http404
    if not p.file or not p.file.storage.exists(p.file.name):
        raise Http404("File jawaban tidak ditemukan di server.")
    return FileResponse(p.file.open("rb"), as_attachment=True, filename=p.nama_file)


# ---------------------------------------------------------------- kelas dibuka dosen
def _semester_buka_kelas() -> list[SemesterAkademik]:
    """Semester tempat dosen boleh membuka kelas: semester aktif dan semester KRS berikutnya."""
    hasil = []
    for sem in (SemesterAkademik.aktif(), krs_svc.semester_krs()):
        if sem and sem not in hasil:
            hasil.append(sem)
    return hasil


def _koordinator(request, kls: Kelas) -> bool:
    """Hanya koordinator yang boleh mengubah/menghapus kelas; anggota tim cukup mengelola isi kelas."""
    if KelasDosen.objects.filter(kelas=kls, dosen_id=request.user.dosen_id,
                                 peran=KelasDosen.Peran.KOORDINATOR).exists():
        return True
    messages.error(request, "Hanya dosen koordinator kelas yang dapat mengubah atau menghapus kelas.")
    return False


@peran_diperlukan("dosen")
def kelas_buat(request):
    """Dosen membuka kelas baru yang ia ampu; ia otomatis tercatat sebagai koordinator (kelas_dosen)."""
    pilihan = _semester_buka_kelas()
    if not pilihan:
        messages.error(request, "Belum ada semester aktif. Hubungi Admin Akademik.")
        return redirect("akademik:beranda")
    form = KelasForm(request.POST or None, dosen=request.user.dosen, semester_pilihan=pilihan,
                     initial={"semester": pilihan[-1]})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            kls = form.save()
            KelasDosen.objects.create(kelas=kls, dosen=request.user.dosen, peran=KelasDosen.Peran.KOORDINATOR)
        messages.success(request, f"Kelas {kls} dibuka untuk {kls.semester}.")
        return redirect("akademik:kelas", kls.pk)
    return render(request, "akademik/kelas_form.html", {"form": form, "baru": True, "pilihan": pilihan})


@peran_diperlukan("dosen")
def kelas_ubah(request, pk: int):
    kls = _wajib_pengampu(request, pk)
    if not _koordinator(request, kls):
        return redirect("akademik:kelas", pk)
    jumlah = kls.peserta.count()
    pilihan = _semester_buka_kelas()
    if kls.semester not in pilihan:
        pilihan.append(kls.semester)
    form = KelasForm(request.POST or None, instance=kls, dosen=request.user.dosen, semester_pilihan=pilihan,
                     jumlah_peserta=jumlah)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            kls = form.save()
            if {"hari", "semester"} & set(form.changed_data):
                # Jadwal pindah hari: geser tanggal pertemuan yang belum punya presensi.
                for p in Pertemuan.objects.filter(kelas=kls, presensi__isnull=True).distinct():
                    p.tanggal = services.tanggal_rencana(kls, p.pertemuan_ke)
                    p.save(update_fields=["tanggal"])
        messages.success(request, "Data kelas disimpan.")
        return redirect("akademik:kelas", kls.pk)
    return render(request, "akademik/kelas_form.html",
                  {"form": form, "baru": False, "kelas": kls, "jumlah_peserta": jumlah, "pilihan": pilihan})


@peran_diperlukan("dosen")
@require_POST
def kelas_hapus(request, pk: int):
    kls = _wajib_pengampu(request, pk)
    if not _koordinator(request, kls):
        return redirect("akademik:kelas", pk)
    if kls.peserta.exists():
        messages.error(request, "Kelas yang sudah dipilih mahasiswa di KRS tidak dapat dihapus. Ubah jadwal atau kuotanya saja.")
        return redirect("akademik:kelas", pk)
    nama = str(kls)
    try:
        with transaction.atomic():
            kls.delete()  # topik, materi, pertemuan, tugas, pengampu ikut terhapus (CASCADE)
    except (ProtectedError, DatabaseError):
        messages.error(request, "Kelas tidak dapat dihapus karena masih dirujuk data lain.")
        return redirect("akademik:kelas", pk)
    messages.success(request, f"Kelas {nama} dihapus.")
    return redirect("akademik:beranda")
