"""Logika modul Tugas (tahap 2): status tugas, Deadline Tracker, pengumpulan, penilaian, rekap nilai.

Pembagian tugas:
- Database: peserta-only, tenggat & keterlambatan, waktu kumpul, audit nilai, notifikasi + pengingat
  (trigger, procedure, event di sql/mysql/08_tugas.sql).
- Python: hak akses halaman, validasi form, pesan yang ramah, membersihkan file bila database menolak.
"""
from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
from typing import Any

from django.db import DatabaseError, connection, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.master.models import Dosen, Kelas, Mahasiswa

from .models import NotifikasiTugas, PengumpulanTugas, Tugas

STATUS_LABEL = {
    "SELESAI": ("Sudah dikumpulkan", "good"),
    "TERLAMBAT": ("Dikumpulkan terlambat", "warning"),
    "BELUM": ("Belum dikumpulkan", ""),
    "LEWAT": ("Lewat tenggat", "critical"),
}


class TugasDitolak(Exception):
    """Aksi tugas ditolak (oleh validasi Python atau trigger database). Pesannya aman ditampilkan."""


def pesan_db(err: DatabaseError) -> str:
    """Ambil MESSAGE_TEXT dari SIGNAL MySQL, mis. (1644, 'Tenggat sudah lewat ...')."""
    return str(err.args[-1]) if err.args else str(err)


def _aware(nilai: datetime | None) -> datetime | None:
    """Kursor mentah MySQL mengembalikan datetime naif (UTC, karena USE_TZ=True)."""
    if nilai is not None and timezone.is_naive(nilai):
        return nilai.replace(tzinfo=dt_timezone.utc)
    return nilai


def sisa_waktu(menit: int | None) -> str:
    if menit is None:
        return ""
    if menit < 0:
        lewat = -menit
        if lewat < 60:
            return f"lewat {lewat} menit"
        if lewat < 1440:
            return f"lewat {lewat // 60} jam"
        return f"lewat {lewat // 1440} hari"
    if menit < 60:
        return f"{menit} menit lagi"
    if menit < 1440:
        return f"{menit // 60} jam lagi"
    return f"{menit // 1440} hari lagi"


def urgensi(menit: int | None) -> str:
    """Warna titik Deadline Tracker: critical < 24 jam (atau lewat), warning < 3 hari, sisanya netral."""
    if menit is None or menit < 1440:
        return "critical"
    if menit < 4320:
        return "warning"
    return ""


# ---------------------------------------------------------------- mahasiswa
def status_tugas(mahasiswa_id: int, *, kelas_id: int | None = None, semester_id: int | None = None) -> list[dict[str, Any]]:
    """Baris v_tugas_mahasiswa untuk satu mahasiswa, urut tenggat terdekat."""
    sql = ["SELECT * FROM v_tugas_mahasiswa WHERE mahasiswa_id = %s"]
    params: list[Any] = [mahasiswa_id]
    if kelas_id is not None:
        sql.append("AND kelas_id = %s")
        params.append(kelas_id)
    if semester_id is not None:
        sql.append("AND semester_id = %s")
        params.append(semester_id)
    sql.append("ORDER BY tenggat, tugas_id")
    with connection.cursor() as cursor:
        cursor.execute(" ".join(sql), params)
        kolom = [c[0] for c in cursor.description]
        baris = [dict(zip(kolom, r)) for r in cursor.fetchall()]
    for b in baris:
        b["tenggat"] = _aware(b["tenggat"])
        b["dikumpulkan_at"] = _aware(b["dikumpulkan_at"])
        b["label"], b["warna"] = STATUS_LABEL.get(b["status"], (b["status"], ""))
        b["sisa"] = sisa_waktu(b["sisa_menit"])
        b["urgensi"] = urgensi(b["sisa_menit"])
        b["masih_bisa"] = b["status"] == "BELUM" or (b["status"] == "LEWAT" and bool(b["terima_terlambat"]))
    return baris


def deadline_tracker(mahasiswa_id: int, semester_id: int, batas: int | None = None) -> dict[str, Any]:
    """Tugas yang masih menunggu dikumpulkan (BELUM, atau LEWAT tetapi masih diterima), urut tenggat."""
    semua = status_tugas(mahasiswa_id, semester_id=semester_id)
    menunggu = [b for b in semua if b["masih_bisa"]]
    return {
        "item": menunggu[:batas] if batas else menunggu,
        "jumlah": len(menunggu),
        "terdekat": next((b for b in menunggu if b["status"] == "BELUM"), None),
        "terlewat": sum(1 for b in semua if b["status"] == "LEWAT" and not b["terima_terlambat"]),
    }


def kumpulkan(tugas: Tugas, mahasiswa: Mahasiswa, berkas, catatan: str) -> PengumpulanTugas:
    """Simpan atau ganti jawaban. Trigger menolak non-peserta, lewat tenggat, atau tugas yang sudah dinilai."""
    sekarang = timezone.now()
    if sekarang > tugas.tenggat and not tugas.terima_terlambat:
        raise TugasDitolak("Tenggat sudah lewat dan tugas ini tidak menerima keterlambatan.")
    p: PengumpulanTugas | None = None
    file_lama = ""
    try:
        with transaction.atomic():
            lama = PengumpulanTugas.objects.select_for_update().filter(tugas=tugas, mahasiswa=mahasiswa).first()
            if lama and lama.nilai is not None:
                raise TugasDitolak("Tugas sudah dinilai, jawaban tidak dapat diganti.")
            p = lama or PengumpulanTugas(tugas=tugas, mahasiswa=mahasiswa)
            file_lama = lama.file.name if lama else ""
            p.file = berkas
            p.catatan = catatan
            p.dikumpulkan_at = sekarang  # ditimpa trigger dengan UTC_TIMESTAMP database
            p.save()
    except DatabaseError as err:
        # File sudah tersimpan ke disk saat save(); buang karena barisnya ditolak database.
        if p is not None and p.file and p.file.name != file_lama:
            p.file.storage.delete(p.file.name)
        raise TugasDitolak(pesan_db(err)) from err
    if file_lama and file_lama != p.file.name:
        p.file.storage.delete(file_lama)
    p.refresh_from_db()
    return p


# ---------------------------------------------------------------- dosen
def ringkasan_kelas(kelas: Kelas) -> list[Tugas]:
    """Daftar tugas kelas + jumlah terkumpul, terlambat, dan sudah dinilai."""
    return list(
        Tugas.objects.filter(kelas=kelas).annotate(
            n_kumpul=Count("pengumpulan", distinct=True),
            n_terlambat=Count("pengumpulan", filter=Q(pengumpulan__terlambat=True), distinct=True),
            n_dinilai=Count("pengumpulan", filter=Q(pengumpulan__nilai__isnull=False), distinct=True),
        ).order_by("-tenggat")
    )


def jumlah_notifikasi_baru(tugas: Tugas) -> int:
    return NotifikasiTugas.objects.filter(tugas=tugas, kode_trigger="TUGAS_BARU").count()


def simpan_nilai(tugas: Tugas, dosen: Dosen, nilai: dict[int, Any], catatan: dict[int, str] | None = None) -> int:
    """nilai: {pengumpulan_id: Decimal | None}, catatan: {pengumpulan_id: teks}.

    Hanya baris yang berubah yang ditulis (audit lebih bersih). Mahasiswa yang nilai/catatannya berubah
    mendapat notifikasi di lonceng.
    """
    from apps.akun.models import Akun
    from apps.notifikasi.models import Notifikasi

    catatan = catatan or {}
    diubah: list[PengumpulanTugas] = []
    try:
        with transaction.atomic():
            for p in PengumpulanTugas.objects.select_for_update().filter(tugas=tugas, pk__in=nilai.keys()):
                baru = nilai[p.pk]
                teks = catatan.get(p.pk, p.catatan_dosen).strip()
                if baru == p.nilai and teks == p.catatan_dosen:
                    continue
                p.nilai = baru
                p.catatan_dosen = teks
                p.dinilai_oleh = dosen if baru is not None else None
                p.save(update_fields=["nilai", "catatan_dosen", "dinilai_oleh"])  # dinilai_at diisi trigger
                diubah.append(p)
            akun = {a.mahasiswa_id: a for a in Akun.objects.filter(mahasiswa_id__in=[p.mahasiswa_id for p in diubah])}
            tautan = f"/akademik/tugas/{tugas.pk}/"
            Notifikasi.objects.bulk_create([
                Notifikasi(
                    akun=akun[p.mahasiswa_id], tipe="TUGAS", tautan=tautan,
                    judul=f"Tugas dinilai: {tugas.judul}"[:200],
                    isi=(f"Nilai {p.nilai}." if p.nilai is not None else "Nilai dibatalkan dosen.")
                        + (f" Catatan dosen: {p.catatan_dosen}" if p.catatan_dosen else ""),
                )
                for p in diubah if p.mahasiswa_id in akun
            ])
    except DatabaseError as err:
        raise TugasDitolak(pesan_db(err)) from err
    return len(diubah)


def rekap_nilai(kelas: Kelas, dosen: Dosen) -> int:
    """Panggil sp_rekap_nilai_tugas: rata-rata nilai tugas -> nilai_komponen TUGAS. Kembalikan jumlah peserta."""
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("CALL sp_rekap_nilai_tugas(%s, %s, @siakad_jumlah)", [kelas.pk, dosen.pk])
            cursor.execute("SELECT @siakad_jumlah")
            return int(cursor.fetchone()[0] or 0)
    except DatabaseError as err:
        raise TugasDitolak(pesan_db(err)) from err


def jalankan_pengingat() -> int:
    """Jalankan sp_kirim_pengingat_tugas sekali (dipakai command pengingat_tugas bila event_scheduler OFF)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM notifikasi_tugas")
        sebelum = cursor.fetchone()[0]
        cursor.execute("CALL sp_kirim_pengingat_tugas()")
        cursor.execute("SELECT COUNT(*) FROM notifikasi_tugas")
        return cursor.fetchone()[0] - sebelum
