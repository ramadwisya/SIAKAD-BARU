"""Data contoh tahap 3-5: semester Genap 2026/2027 dengan periode KRS terbuka, kelas paket 2, 4, dan 6,
tagihan UKT semester itu, dan beberapa KRS bimbingan dosen wali demo (diajukan lewat sp_ajukan_krs).

Dipanggil oleh `seed_data` (database baru) dan `seed_krs` (database yang sudah berisi data).
Semua data sintetis.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from apps.akun.services import GRUP_DEMO
from apps.keuangan.models import Pembayaran, TagihanUKT
from apps.master.models import Dosen, Kelas, KelasDosen, Mahasiswa, MataKuliah, SemesterAkademik
from apps.notifikasi.models import Notifikasi

from . import krs as krs_svc
from .models import Krs

KODE = "20262"
SLOT = [(h, j) for h in range(1, 6) for j in (time(7, 0), time(9, 40), time(13, 0))]
BANK = ["BNI", "BRI", "Mandiri", "BTN", "BSI"]
KUOTA_KELAS = 160  # satu kelas per mata kuliah menampung satu angkatan penuh


def _semester() -> SemesterAkademik:
    sekarang = timezone.now().replace(microsecond=0)
    sem, _ = SemesterAkademik.objects.get_or_create(
        kode=KODE,
        defaults={"tahun_ajaran": "2026/2027", "jenis": SemesterAkademik.Jenis.GENAP,
                  "tgl_mulai": date(2027, 2, 15), "tgl_selesai": date(2027, 7, 9), "is_aktif": False},
    )
    # Periode KRS dibuka untuk demo: kemarin s.d. 14 hari lagi (Admin Prodi bisa menutup/membuka ulang).
    sem.krs_mulai = sekarang - timedelta(days=1)
    sem.krs_selesai = sekarang + timedelta(days=14)
    sem.save(update_fields=["krs_mulai", "krs_selesai"])
    return sem


def _kelas(sem: SemesterAkademik, rng: random.Random) -> int:
    if Kelas.objects.filter(semester=sem).exists():
        return 0
    dosen = list(Dosen.objects.filter(is_aktif=True).order_by("id"))
    dibuat = 0
    for paket in (2, 4, 6):
        daftar = list(MataKuliah.objects.filter(semester_paket=paket).order_by("kode"))
        for (hari, mulai), mk in zip(rng.sample(SLOT, len(daftar)), daftar):
            selesai = (datetime.combine(date.today(), mulai) + timedelta(minutes=50 * mk.sks)).time()
            kelas = Kelas.objects.create(
                mata_kuliah=mk, semester=sem, hari=hari, jam_mulai=mulai, jam_selesai=selesai,
                kode_kelas=("G" if mk.jenis == "MKU" else "D") + f"{rng.randint(100, 599)}",
                ruang=f"GKB {rng.randint(1, 4)}.{rng.randint(1, 12):02d}", kuota=KUOTA_KELAS,
            )
            KelasDosen.objects.create(kelas=kelas, dosen=rng.choice(dosen), peran=KelasDosen.Peran.KOORDINATOR)
            dibuat += 1
    return dibuat


def _tagihan(sem: SemesterAkademik, rng: random.Random) -> int:
    """Tagihan UKT semester genap. Akun demo dibuat lunas; lainnya 85% lunas, 15% belum (tanpa cicilan)."""
    sekarang = timezone.now()
    sudah = set(TagihanUKT.objects.filter(semester=sem).values_list("mahasiswa_id", flat=True))
    mhs_demo = set(Mahasiswa.objects.filter(akun__groups__name=GRUP_DEMO).values_list("pk", flat=True))
    pembayaran: list[Pembayaran] = []
    n = 0
    for mhs in (Mahasiswa.objects.filter(status=Mahasiswa.Status.AKTIF).exclude(pk__in=sudah)
                .select_related("kelompok_ukt").order_by("npm")):
        t = TagihanUKT.objects.create(
            mahasiswa=mhs, semester=sem, nominal=mhs.kelompok_ukt.nominal,
            no_va=f"88{mhs.npm}{KODE[2:]}", jatuh_tempo=sem.tgl_mulai - timedelta(days=7),
        )
        n += 1
        demo = mhs.pk in mhs_demo
        acak = rng.random()
        ref = f"G{KODE}{mhs.npm}"
        dibayar = sekarang - timedelta(days=rng.randint(1, 5), hours=rng.randint(0, 8))
        if demo or acak < 0.85:  # dulu 75% lunas + 10% cicilan; kini keduanya lunas penuh (urutan RNG sama)
            pembayaran.append(Pembayaran(tagihan=t, bank=rng.choice(BANK), no_referensi=ref, jumlah=t.nominal,
                                         dibayar_at=dibayar))
        # sisanya: belum bayar -> KRS ditolak fn_boleh_krs (bisa didemokan: Superadmin mencatat pembayaran)
    Pembayaran.objects.bulk_create(pembayaran, batch_size=500)  # trigger pelunasan jalan per baris
    return n


def _krs_contoh(sem: SemesterAkademik) -> int:
    """KRS bimbingan dosen wali demo: lewat sp_ajukan_krs (aturan ikut teruji), lalu 1 disetujui, 1 revisi.

    Mahasiswa akun demo (grup "Akun Demo") sengaja dibiarkan belum mengisi agar alurnya bisa dicoba sendiri.
    """
    n = 0
    for dosen in Dosen.objects.filter(akun__groups__name=GRUP_DEMO):
        bimbingan = (Mahasiswa.objects.filter(dosen_wali=dosen, status=Mahasiswa.Status.AKTIF)
                     .exclude(akun__groups__name=GRUP_DEMO).exclude(krs__semester=sem).order_by("npm"))
        diajukan: list[Krs] = []
        for mhs in bimbingan:
            if len(diajukan) >= 5:
                break
            if not krs_svc.boleh_krs(mhs.id, sem.id):
                continue
            tawaran = krs_svc.kelas_ditawarkan(mhs, sem, None)
            pilih = sorted(krs_svc.saran_paket(mhs, tawaran))
            if not pilih:
                continue
            try:
                diajukan.append(krs_svc.ajukan(mhs, sem, pilih))
            except krs_svc.KrsDitolak:
                continue
        if diajukan:
            krs_svc.putuskan(diajukan[0], dosen, Krs.Status.DISETUJUI, "")
        if len(diajukan) > 1:
            krs_svc.putuskan(diajukan[1], dosen, Krs.Status.REVISI,
                             "Tambahkan satu mata kuliah pilihan agar sesuai paket kurikulum MBKM.")
        n += len(diajukan)
    return n


def isi_krs(rng: random.Random) -> dict[str, int]:
    sem = _semester()
    return {"kelas": _kelas(sem, rng), "tagihan": _tagihan(sem, rng), "krs": _krs_contoh(sem)}


def hapus_krs() -> None:
    """Hapus semester genap contoh beserta kelas, tagihan, pembayaran, KRS, dan notifikasi KRS."""
    sem = SemesterAkademik.objects.filter(kode=KODE).first()
    Notifikasi.objects.filter(tipe="KRS").delete()
    if sem is None:
        return
    Krs.objects.filter(semester=sem).delete()
    tagihan = TagihanUKT.objects.filter(semester=sem)
    Pembayaran.objects.filter(tagihan__in=tagihan).delete()
    tagihan.delete()
    KelasDosen.objects.filter(kelas__semester=sem).delete()
    Kelas.objects.filter(semester=sem).delete()
    sem.delete()
