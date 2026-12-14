"""Data contoh modul Akademik (pertemuan, presensi, topik, materi, tugas) untuk semester aktif.

Dipanggil oleh `seed_data` (database baru) dan `seed_akademik` (database yang sudah terisi).
Semua data sintetis. Pertemuan yang tanggalnya sudah lewat ditandai SELESAI dan diberi presensi;
presensi dimasukkan lewat INSERT biasa sehingga trigger trg_presensi_bi ikut teruji.
"""
from __future__ import annotations

import random
from datetime import date

from datetime import timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import connection
from django.db.models import Q
from django.utils import timezone

from apps.administrasi.models import Krs, KrsDetail, NilaiKomponen
from apps.akun.services import GRUP_DEMO
from apps.master.models import Kelas, PengaturanAkademik, SemesterAkademik

from . import services
from .models import Materi, NotifikasiTugas, PengumpulanTugas, Pertemuan, Presensi, Topik, Tugas

TOPIK_KHUSUS = {
    "SD211115": ["Review SQL dan normalisasi", "Indexing dan EXPLAIN ANALYZE", "View, function, dan procedure",
                 "Trigger dan audit log", "Transaksi dan isolation level"],
    "SD211123": ["Kontrak kuliah dan siklus analisis data", "Statistik deskriptif dan visualisasi",
                 "Data hilang dan outlier", "Korelasi dan analisis multivariat"],
    "SD211114": ["Regresi linier sederhana", "Regresi linier berganda", "Uji asumsi klasik",
                 "Regresi logistik"],
    "SD211105": ["Apa itu sains data", "Siklus proyek data", "Mengenal Python dan Jupyter", "Etika data"],
}
TOPIK_UMUM = ["Kontrak kuliah dan pengantar", "Konsep dasar", "Latihan dan studi kasus", "Review sebelum ETS"]
LINK_CONTOH = "https://docs.python.org/3/tutorial/"


def _profil(rng: random.Random) -> tuple[float, float, float]:
    """Peluang (alpa, izin, sakit). Sekitar 15% mahasiswa sering absen agar ada contoh di bawah 80%."""
    if rng.random() < 0.15:
        return 0.22, 0.03, 0.03
    return 0.03, 0.02, 0.02


def _status(rng: random.Random, profil: tuple[float, float, float]) -> str:
    alpa, izin, sakit = profil
    x = rng.random()
    if x < alpa:
        return "A"
    if x < alpa + izin:
        return "I"
    if x < alpa + izin + sakit:
        return "S"
    return "H"


def _isi_materi(kelas: Kelas, judul_topik: list[str], dosen) -> tuple[int, int]:
    n_topik = n_materi = 0
    for urutan, judul in enumerate(judul_topik, start=1):
        topik = Topik.objects.create(kelas=kelas, judul=judul, urutan=urutan)
        n_topik += 1
        isi = (
            f"# {kelas.mata_kuliah.nama} - {judul}\n\n"
            "Materi contoh (data sintetis untuk pengembangan SIAKAD Sains Data).\n"
            "Ganti dengan materi asli dari dosen pengampu.\n"
        )
        materi = Materi(topik=topik, judul=f"Modul {urutan}: {judul}", tipe=Materi.Tipe.FILE, diunggah_oleh=dosen)
        materi.file.save(f"modul-{urutan}.md", ContentFile(isi.encode("utf-8")), save=False)
        materi.save()
        n_materi += 1
        if urutan == 1:
            Materi.objects.create(topik=topik, judul="Referensi: tutorial Python resmi", tipe=Materi.Tipe.LINK,
                                  url=LINK_CONTOH, diunggah_oleh=dosen)
            n_materi += 1
    return n_topik, n_materi


def isi_akademik(rng: random.Random, hari_ini: date | None = None) -> dict[str, int]:
    hari_ini = hari_ini or timezone.localdate()
    semester = SemesterAkademik.aktif()
    hasil = {"kelas": 0, "pertemuan_selesai": 0, "presensi": 0, "topik": 0, "materi": 0, "nilai_berjalan": 0}
    if semester is None:
        return hasil

    profil: dict[int, tuple[float, float, float]] = {}
    presensi: list[Presensi] = []
    kelas_aktif = (Kelas.objects.filter(semester=semester).select_related("mata_kuliah", "semester")
                   .prefetch_related("pengampu__dosen").order_by("mata_kuliah__kode"))
    for kelas in kelas_aktif:
        hasil["kelas"] += 1
        pengampu = kelas.pengampu.all()
        dosen = pengampu[0].dosen if pengampu else None
        judul_topik = TOPIK_KHUSUS.get(kelas.mata_kuliah_id, TOPIK_UMUM)

        t, m = _isi_materi(kelas, judul_topik, dosen)
        hasil["topik"] += t
        hasil["materi"] += m

        pertemuan = services.pastikan_pertemuan(kelas)
        peserta = [p["mahasiswa_id"] for p in services.peserta_kelas(kelas.id)]
        selesai = [p for p in pertemuan if p.tanggal < hari_ini]
        for p in selesai:
            p.status = Pertemuan.Status.SELESAI
            p.dicatat_oleh = dosen
            p.topik = judul_topik[min(len(judul_topik) - 1, (p.pertemuan_ke - 1) * len(judul_topik) // 15)]
            for mahasiswa_id in peserta:
                if mahasiswa_id not in profil:
                    profil[mahasiswa_id] = _profil(rng)
                presensi.append(Presensi(pertemuan=p, mahasiswa_id=mahasiswa_id,
                                         status=_status(rng, profil[mahasiswa_id]), dicatat_oleh=dosen))
        Pertemuan.objects.bulk_update(selesai, ["status", "dicatat_oleh", "topik"])
        hasil["pertemuan_selesai"] += len(selesai)

    Presensi.objects.bulk_create(presensi, batch_size=1000)
    hasil["presensi"] = len(presensi)
    pastikan_pengaturan()
    hasil["nilai_berjalan"] = isi_nilai_berjalan(rng)
    hasil.update(isi_tugas(rng))
    return hasil


PENGATURAN_TAHAP5 = [
    ("sks_lulus", "144", "Syarat SKS lulus S1 (progres studi)"),
    ("ambang_waspada_hadir_persen", "85", "Peringatan kehadiran dini mulai di bawah angka ini"),
]


def pastikan_pengaturan() -> None:
    """Tambahkan kunci pengaturan tahap 5 tanpa mengubah nilai yang sudah ada."""
    for kunci, nilai, ket in PENGATURAN_TAHAP5:
        PengaturanAkademik.objects.get_or_create(kunci=kunci, defaults={"nilai": nilai, "keterangan": ket})


def isi_nilai_berjalan(rng: random.Random) -> int:
    """Nilai ETS semester aktif (ETS sudah lewat).

    TUGAS dan EAS belum diisi, jadi nilai akhir tetap kosong (sp_hitung_nilai_akhir butuh 3 komponen).
    """
    semester = SemesterAkademik.aktif()
    if semester is None:
        return 0
    detail = (KrsDetail.objects.filter(krs__semester=semester, krs__status=Krs.Status.DISETUJUI)
              .select_related("krs").prefetch_related("kelas__pengampu").order_by("id"))
    kemampuan: dict[int, float] = {}
    sudah = set(NilaiKomponen.objects.filter(krs_detail__krs__semester=semester).values_list("krs_detail_id", "komponen"))
    baru = []
    for d in detail:
        k = kemampuan.setdefault(d.krs.mahasiswa_id, rng.gauss(72, 9))
        pengampu = d.kelas.pengampu.all()
        dosen_id = pengampu[0].dosen_id if pengampu else None
        for komponen, geser, sebar in (("KUIS", 2, 6), ("ETS", -3, 8)):
            if (d.id, komponen) in sudah:
                continue
            nilai = max(0.0, min(100.0, k + geser + rng.gauss(0, sebar)))
            if komponen == "KUIS":
                continue  # undian tetap dipakai agar urutan RNG (data seed berikutnya) tidak bergeser
            baru.append(NilaiKomponen(krs_detail=d, komponen=komponen, nilai=Decimal(f"{nilai:.2f}"),
                                      diinput_oleh_id=dosen_id))
    NilaiKomponen.objects.bulk_create(baru, batch_size=1000)  # trigger membuat baris nilai (masih kosong)
    return len(baru)


def hapus_akademik() -> None:
    """Kosongkan tabel akademik (tahap 1 dan tugas) beserta file contoh."""
    for m in Materi.objects.exclude(file=""):
        m.file.delete(save=False)
    hapus_tugas()
    semester = SemesterAkademik.aktif()
    if semester:
        # Ambil id dulu, baru hapus berdasarkan id. DELETE yang ikut JOIN ke tabel nilai ditolak MySQL
        # (error 1442), karena trigger trg_nilai_komponen_ad mengubah tabel nilai lewat sp_hitung_nilai_akhir.
        ids = list(NilaiKomponen.objects.filter(
            krs_detail__krs__semester=semester, komponen__in=["TUGAS", "ETS"],
            krs_detail__nilai__dikunci=False).values_list("pk", flat=True))
        for i in range(0, len(ids), 500):
            NilaiKomponen.objects.filter(pk__in=ids[i:i + 500]).delete()
    Presensi.objects.all().delete()
    Pertemuan.objects.all().delete()
    Materi.objects.all().delete()
    Topik.objects.all().delete()


# ====================================================================== tahap 2: tugas
TUGAS_KHUSUS = {
    "SD211115": ["Laporan Sementara 1: Normalisasi dan ERD", "Laporan Sementara 2: Indexing dan EXPLAIN",
                 "Laporan Sementara 3: View, Function, dan Procedure", "Laporan Sementara 4: Trigger dan Audit Log"],
}
TUGAS_UMUM = ["Tugas 1: Ringkasan materi", "Tugas 2: Latihan soal", "Tugas 3: Studi kasus", "Tugas 4: Proyek mini"]
# (hari relatif terhadap sekarang, terima terlambat, peluang mengumpulkan, peluang terlambat bila boleh)
POLA_TUGAS = [(-10, False, 0.85, 0.0), (-2, True, 0.75, 0.3), (2, False, 0.3, 0.0), (9, True, 0.0, 0.0)]
FILE_JAWABAN_CONTOH = "tugas/contoh/jawaban-contoh.md"


class _ModeSeed:
    """SET @siakad_seed = 1 selama seed: trigger tidak mengirim notifikasi dan menerima waktu kumpul lampau."""

    def __enter__(self):
        with connection.cursor() as c:
            c.execute("SET @siakad_seed = 1")

    def __exit__(self, *exc):
        with connection.cursor() as c:
            c.execute("SET @siakad_seed = NULL")


def _file_jawaban_contoh() -> str:
    if not default_storage.exists(FILE_JAWABAN_CONTOH):
        isi = "# Jawaban contoh\n\nFile sintetis untuk pengembangan SIAKAD Sains Data.\n"
        return default_storage.save(FILE_JAWABAN_CONTOH, ContentFile(isi.encode("utf-8")))
    return FILE_JAWABAN_CONTOH


def isi_tugas(rng: random.Random) -> dict[str, int]:
    """4 tugas per kelas aktif: 2 sudah lewat (satu menerima keterlambatan), 2 akan datang.

    Pengumpulan dimasukkan lewat INSERT biasa sehingga trigger trg_pengumpulan_bi ikut teruji
    (peserta saja, kolom terlambat dihitung database). Sebagian jawaban tugas kedua sengaja belum dinilai
    agar dosen bisa mencoba penilaian dan rekap.
    """
    semester = SemesterAkademik.aktif()
    hasil = {"tugas": 0, "pengumpulan": 0}
    if semester is None:
        return hasil
    sekarang = timezone.now().replace(second=0, microsecond=0)
    jawaban = _file_jawaban_contoh()
    with _ModeSeed():
        for kelas in (Kelas.objects.filter(semester=semester).select_related("mata_kuliah")
                      .prefetch_related("pengampu").order_by("mata_kuliah__kode")):
            pengampu = kelas.pengampu.all()
            dosen_id = pengampu[0].dosen_id if pengampu else None
            peserta = [p["mahasiswa_id"] for p in services.peserta_kelas(kelas.id)]
            judul = TUGAS_KHUSUS.get(kelas.mata_kuliah_id, TUGAS_UMUM)
            for i, (hari, terlambat_boleh, p_kumpul, p_telat) in enumerate(POLA_TUGAS):
                tenggat = (sekarang + timedelta(days=hari)).replace(hour=16, minute=59)  # 16.59 UTC = 23.59 WIB
                tugas = Tugas.objects.create(
                    kelas=kelas, judul=judul[i], tenggat=tenggat, terima_terlambat=terlambat_boleh,
                    deskripsi="Kerjakan sesuai modul pada topik terkait. Unggah dalam satu file (PDF atau ipynb).",
                    dibuat_oleh_id=dosen_id,
                )
                # Tugas lampau diterbitkan dua minggu sebelum tenggat; tugas mendatang diterbitkan kemarin.
                dibuat = tenggat - timedelta(days=14) if hari < 0 else sekarang - timedelta(days=1)
                Tugas.objects.filter(pk=tugas.pk).update(dibuat_at=dibuat)
                hasil["tugas"] += 1
                for mahasiswa_id in peserta:
                    if rng.random() >= p_kumpul:
                        continue
                    if terlambat_boleh and hari < 0 and rng.random() < p_telat:
                        waktu = min(tenggat + timedelta(hours=rng.randint(1, 40)), sekarang - timedelta(hours=1))
                    else:
                        awal = max(dibuat, sekarang - timedelta(days=30))
                        batas = min(tenggat, sekarang) - timedelta(minutes=5)
                        waktu = awal + (batas - awal) * rng.random() if batas > awal else batas
                    p = PengumpulanTugas(tugas=tugas, mahasiswa_id=mahasiswa_id, dikumpulkan_at=waktu,
                                         catatan="" if rng.random() < 0.7 else "Mohon koreksinya, Bu/Pak.")
                    p.file.name = jawaban
                    p.save()
                    hasil["pengumpulan"] += 1
                    dinilai = hari < 0 and (i == 0 or rng.random() < 0.7)
                    if dinilai:
                        p.nilai = Decimal(f"{max(40.0, min(100.0, rng.gauss(80, 9))):.2f}")
                        p.dinilai_oleh_id = dosen_id
                        p.save(update_fields=["nilai", "dinilai_oleh"])
    return hasil


def notifikasi_awal_tugas() -> int:
    """Dijalankan setelah akun demo aktif.

    1. Akun demo mahasiswa (grup "Akun Demo") dikosongkan pengumpulannya untuk tugas yang masih bisa
       dikerjakan, agar Deadline Tracker dan pengingat bisa langsung dicoba.
    2. Notifikasi TUGAS_BARU untuk tugas yang akan datang dibuat lewat sp_notifikasi_tugas.
       Emailnya ditandai terkirim agar antrean tidak berisi ratusan email contoh.
    """
    from apps.notifikasi.models import AntreanEmail

    sekarang = timezone.now()
    lewat_terima = Q(tenggat__lt=sekarang, terima_terlambat=True, tenggat__gte=sekarang - timedelta(days=3))
    PengumpulanTugas.objects.filter(
        Q(tugas__tenggat__gte=sekarang) | Q(tugas__in=Tugas.objects.filter(lewat_terima)),
        mahasiswa__akun__groups__name=GRUP_DEMO,
    ).delete()

    sebelum = NotifikasiTugas.objects.count()
    with connection.cursor() as c:
        for tugas_id in Tugas.objects.filter(tenggat__gt=sekarang).values_list("pk", flat=True):
            c.execute("CALL sp_notifikasi_tugas(%s, 'TUGAS_BARU')", [tugas_id])
    AntreanEmail.objects.filter(status=AntreanEmail.Status.PENDING, subjek__startswith="[SIAKAD] Tugas baru:").update(
        status=AntreanEmail.Status.TERKIRIM, terkirim_at=sekarang, error="seed: tidak benar-benar dikirim")
    return NotifikasiTugas.objects.count() - sebelum


def hapus_tugas() -> None:
    """Hapus tugas, pengumpulan, dan notifikasi tugas (notifikasi lonceng bertipe TUGAS ikut dihapus)."""
    from apps.notifikasi.models import Notifikasi

    nama_file = set(PengumpulanTugas.objects.exclude(file="").values_list("file", flat=True))
    nama_file |= set(Tugas.objects.exclude(lampiran="").values_list("lampiran", flat=True))
    NotifikasiTugas.objects.all().delete()
    Notifikasi.objects.filter(tipe="TUGAS").delete()
    PengumpulanTugas.objects.all().delete()
    Tugas.objects.all().delete()
    for nama in nama_file:
        if default_storage.exists(nama):
            default_storage.delete(nama)


def pastikan_dosen_demo_mengajar(jumlah: int = 2) -> int:
    """Dosen akun demo (grup "Akun Demo") yang tidak mengajar di semester aktif dijadikan dosen ANGGOTA
    di beberapa kelas, agar halaman kelas, tugas, dan penilaian bisa langsung dicoba. Basis Data Lanjut
    (SD211115) diutamakan. Pembagian pengampu di seed acak, sehingga tanpa ini dosen demo bisa tidak punya kelas.
    """
    from apps.master.models import Dosen, KelasDosen

    semester = SemesterAkademik.aktif()
    if semester is None:
        return 0
    ditambah = 0
    for dosen in Dosen.objects.filter(akun__groups__name=GRUP_DEMO).exclude(pengampuan__kelas__semester=semester):
        kelas = sorted(Kelas.objects.filter(semester=semester).order_by("id"),
                       key=lambda k: k.mata_kuliah_id != "SD211115")[:jumlah]
        for k in kelas:
            KelasDosen.objects.get_or_create(kelas=k, dosen=dosen, defaults={"peran": KelasDosen.Peran.ANGGOTA})
            ditambah += 1
    return ditambah
