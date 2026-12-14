"""Logika modul Akademik tahap 1 (akses kelas, pertemuan, presensi).

Pembagian tugas:
- Database menjaga aturan yang harus selalu benar (UNIQUE, CHECK, trigger peserta, audit, rumus kehadiran).
- Python menjaga alur (siapa boleh membuka halaman apa, tanggal pertemuan, validasi form).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from django.db import connection, transaction
from django.db.models import Max
from django.http import Http404
from django.utils import timezone

from apps.administrasi.models import Krs
from apps.master.models import Dosen, Kelas, KelasDosen

from .models import JUMLAH_PERTEMUAN, Pertemuan, Presensi, Topik

MINGGU_ETS = 8  # minggu ke-8 dipakai ETS, jadi pertemuan 8 jatuh di minggu ke-9
PERAN_PENGAMPU = "pengampu"
PERAN_PESERTA = "peserta"


# ---------------------------------------------------------------- akses
def akses_kelas(akun, kelas_id: int) -> tuple[Kelas, str]:
    """Kembalikan (kelas, peran di kelas). Selain pengampu dan peserta (KRS Disetujui) -> 404 (BR-08).

    Sengaja 404, bukan 403, agar orang lain tidak bisa menebak id kelas yang ada.
    """
    try:
        kelas = Kelas.objects.select_related("mata_kuliah", "semester").get(pk=kelas_id)
    except Kelas.DoesNotExist as exc:
        raise Http404 from exc

    if akun.peran == "dosen" and KelasDosen.objects.filter(kelas=kelas, dosen_id=akun.dosen_id).exists():
        return kelas, PERAN_PENGAMPU
    if akun.peran == "mahasiswa" and kelas.peserta.filter(
        krs__mahasiswa_id=akun.mahasiswa_id, krs__status=Krs.Status.DISETUJUI
    ).exists():
        return kelas, PERAN_PESERTA
    raise Http404


# ---------------------------------------------------------------- pertemuan
def tanggal_rencana(kelas: Kelas, pertemuan_ke: int) -> date:
    """Tanggal pertemuan ke-n: hari kuliah pertama sejak awal semester + n-1 minggu, melewati minggu ETS."""
    mulai = kelas.semester.tgl_mulai
    geser_hari = (kelas.hari - 1 - mulai.weekday()) % 7  # kelas.hari: 1 = Senin; weekday(): 0 = Senin
    minggu = pertemuan_ke - 1 if pertemuan_ke < MINGGU_ETS else pertemuan_ke
    return mulai + timedelta(days=geser_hari + 7 * minggu)


def pastikan_pertemuan(kelas: Kelas) -> list[Pertemuan]:
    """Buat 15 baris pertemuan bila belum lengkap (idempoten), lalu kembalikan urut pertemuan_ke."""
    ada = set(Pertemuan.objects.filter(kelas=kelas).values_list("pertemuan_ke", flat=True))
    kurang = [
        Pertemuan(kelas=kelas, pertemuan_ke=n, tanggal=tanggal_rencana(kelas, n))
        for n in range(1, JUMLAH_PERTEMUAN + 1)
        if n not in ada
    ]
    if kurang:
        # ignore_conflicts: aman bila dua dosen membuka halaman bersamaan (UNIQUE kelas, pertemuan_ke).
        Pertemuan.objects.bulk_create(kurang, ignore_conflicts=True)
    return list(Pertemuan.objects.filter(kelas=kelas).order_by("pertemuan_ke"))


def pertemuan_bawaan(daftar: list[Pertemuan], hari_ini: date) -> int:
    """Pertemuan yang dibuka default di tab presensi dosen: pertemuan terakhir yang tanggalnya sudah lewat/hari ini."""
    sudah = [p.pertemuan_ke for p in daftar if p.tanggal <= hari_ini]
    return max(sudah) if sudah else 1


# ---------------------------------------------------------------- query ke view SQL
def _dict_rows(sql: str, params: list[Any]) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        kolom = [c[0] for c in cursor.description]
        return [dict(zip(kolom, baris)) for baris in cursor.fetchall()]


def peserta_kelas(kelas_id: int) -> list[dict[str, Any]]:
    return _dict_rows(
        "SELECT mahasiswa_id, npm, nama FROM v_peserta_kelas WHERE kelas_id = %s ORDER BY npm", [kelas_id]
    )


def rekap_presensi(*, kelas_id: int | None = None, mahasiswa_id: int | None = None,
                   semester_id: int | None = None) -> list[dict[str, Any]]:
    syarat, params = [], []
    for kolom, nilai in (("kelas_id", kelas_id), ("mahasiswa_id", mahasiswa_id), ("semester_id", semester_id)):
        if nilai is not None:
            syarat.append(f"{kolom} = %s")  # nama kolom dari daftar tetap di atas, bukan dari input pengguna
            params.append(nilai)
    where = f"WHERE {' AND '.join(syarat)}" if syarat else ""
    rows = _dict_rows(
        f"""
        SELECT kelas_id, mahasiswa_id, pertemuan_selesai, hadir, izin, sakit, alpa, persen_hadir, layak_ujian
        FROM v_rekap_presensi {where}
        """,
        params,
    )
    for r in rows:
        r["hadir_total"] = int(r["hadir"]) + int(r["izin"]) + int(r["sakit"])  # H + I + S (BR-12)
    return rows


# ---------------------------------------------------------------- presensi
class PresensiTidakValid(ValueError):
    pass


def simpan_presensi(pertemuan_id: int, dosen: Dosen, status_per_mahasiswa: dict[int, str], topik: str) -> tuple[int, int]:
    """Simpan presensi satu pertemuan sekaligus. Mengembalikan (jumlah baris baru, jumlah baris diubah).

    Satu transaksi: kalau satu baris ditolak trigger (mis. bukan peserta), semuanya batal.
    """
    status_sah = set(Presensi.Status.values)
    if any(s not in status_sah for s in status_per_mahasiswa.values()):
        raise PresensiTidakValid("Status presensi hanya boleh H, I, S, atau A.")

    with transaction.atomic():
        # Kunci baris pertemuan agar dua penyimpanan bersamaan tidak saling menimpa diam-diam.
        pt = Pertemuan.objects.select_for_update().get(pk=pertemuan_id)
        if pt.tanggal > timezone.localdate():
            raise PresensiTidakValid(f"Pertemuan {pt.pertemuan_ke} dijadwalkan {pt.tanggal:%d-%m-%Y}, belum bisa diisi.")

        peserta = {p["mahasiswa_id"] for p in peserta_kelas(pt.kelas_id)}
        if set(status_per_mahasiswa) != peserta:
            raise PresensiTidakValid("Daftar peserta berubah sejak halaman dibuka. Muat ulang halaman lalu simpan lagi.")

        lama = {p.mahasiswa_id: p for p in Presensi.objects.filter(pertemuan=pt)}
        baru, diubah = [], []
        sekarang = timezone.now()
        for mahasiswa_id, status in status_per_mahasiswa.items():
            p = lama.get(mahasiswa_id)
            if p is None:
                baru.append(Presensi(pertemuan=pt, mahasiswa_id=mahasiswa_id, status=status, dicatat_oleh=dosen))
            elif p.status != status:
                p.status, p.dicatat_oleh, p.diubah_at = status, dosen, sekarang
                diubah.append(p)

        Presensi.objects.bulk_create(baru)
        if diubah:
            # bulk_update tetap memicu trigger per baris, jadi audit trg_presensi_au tetap tercatat.
            Presensi.objects.bulk_update(diubah, ["status", "dicatat_oleh", "diubah_at"])

        pt.status = Pertemuan.Status.SELESAI
        pt.dicatat_oleh = dosen
        pt.topik = topik.strip()[:200]
        pt.save(update_fields=["status", "dicatat_oleh", "topik", "diperbarui_at"])
    return len(baru), len(diubah)


# ---------------------------------------------------------------- topik
def tambah_topik(kelas: Kelas, judul: str) -> Topik:
    with transaction.atomic():
        Kelas.objects.select_for_update().filter(pk=kelas.pk).first()  # serialisasi penomoran urutan
        urutan = (Topik.objects.filter(kelas=kelas).aggregate(m=Max("urutan"))["m"] or 0) + 1
        return Topik.objects.create(kelas=kelas, judul=judul.strip(), urutan=urutan)
