"""Logika KRS (tahap 3): periode, daftar kelas yang ditawarkan, pengajuan, keputusan dosen wali.

Aturan KRS ditegakkan oleh database (sp_ajukan_krs, sp_putuskan_krs, trg_krs_bu di sql/mysql/09_krs.sql).
Python hanya menyiapkan tampilan (kelas yang bisa dipilih, kuota, prasyarat) dan menerjemahkan SIGNAL
menjadi pesan yang ramah. Jadi walaupun form diakali, data yang tidak sah tetap ditolak database.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from apps.master.models import Dosen, Kelas, Mahasiswa, SemesterAkademik

from .models import Krs, KrsDetail


class KrsDitolak(Exception):
    """Pengajuan/keputusan KRS ditolak. Pesannya aman ditampilkan ke pengguna."""


def pesan_db(err: DatabaseError) -> str:
    return str(err.args[-1]) if err.args else str(err)


def _rows(sql: str, params: list[Any]) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        kolom = [c[0] for c in cursor.description]
        return [dict(zip(kolom, r)) for r in cursor.fetchall()]


def menit(nilai: Any) -> int:
    """Kolom TIME dari kursor mentah MySQL berupa timedelta (bukan datetime.time). Ubah ke menit sejak 00.00."""
    if isinstance(nilai, timedelta):
        return int(nilai.total_seconds() // 60)
    return nilai.hour * 60 + nilai.minute


def jam(nilai: Any) -> str:
    m = menit(nilai)
    return f"{m // 60:02d}.{m % 60:02d}"


def _rapikan_jadwal(baris: list[dict[str, Any]]) -> None:
    hari = dict(Kelas.Hari.choices)
    for b in baris:
        b["hari_label"] = hari.get(b["hari"], b["hari"])
        b["menit_mulai"], b["menit_selesai"] = menit(b["jam_mulai"]), menit(b["jam_selesai"])
        b["jadwal"] = f"{b['hari_label']} {jam(b['jam_mulai'])}–{jam(b['jam_selesai'])}"


def _skalar(sql: str, params: list[Any]) -> Any:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        baris = cursor.fetchone()
        return baris[0] if baris else None


# ---------------------------------------------------------------- periode
def semester_krs() -> SemesterAkademik | None:
    """Semester yang KRS-nya sedang/akan diisi: yang periodenya terbuka, atau semester sesudah semester aktif."""
    sekarang = timezone.now()
    terbuka = (SemesterAkademik.objects.filter(krs_mulai__lte=sekarang, krs_selesai__gte=sekarang)
               .order_by("-kode").first())
    if terbuka:
        return terbuka
    aktif = SemesterAkademik.aktif()
    lanjut = SemesterAkademik.objects.filter(kode__gt=aktif.kode) if aktif else SemesterAkademik.objects.none()
    return lanjut.order_by("kode").first()


def periode_terbuka(semester: SemesterAkademik | None) -> bool:
    if not semester or not semester.krs_mulai or not semester.krs_selesai:
        return False
    return semester.krs_mulai <= timezone.now() <= semester.krs_selesai


def atur_periode(semester: SemesterAkademik, buka: bool, hari: int = 14) -> None:
    """Admin Prodi membuka (sekarang s.d. +hari) atau menutup (selesai = sekarang) periode KRS."""
    sekarang = timezone.now().replace(microsecond=0)
    if buka:
        semester.krs_mulai = sekarang
        semester.krs_selesai = sekarang + timedelta(days=hari)
    else:
        semester.krs_selesai = sekarang
        if semester.krs_mulai is None or semester.krs_mulai > sekarang:
            semester.krs_mulai = sekarang
    semester.save(update_fields=["krs_mulai", "krs_selesai"])


# ---------------------------------------------------------------- mahasiswa
def boleh_krs(mahasiswa_id: int, semester_id: int) -> bool:
    return bool(_skalar("SELECT fn_boleh_krs(%s, %s)", [mahasiswa_id, semester_id]))


def semester_ke(mahasiswa_id: int) -> int:
    return int(_skalar("SELECT fn_semester_ke(%s)", [mahasiswa_id]) or 1)


def kelas_ditawarkan(mhs: Mahasiswa, semester: SemesterAkademik, krs: Krs | None) -> list[dict[str, Any]]:
    """Kelas semester KRS + kuota (v_kuota_kelas) + status prasyarat (fn_prasyarat_terpenuhi) untuk mahasiswa ini.

    Kursi milik KRS mahasiswa ini sendiri (bila sedang diajukan) tidak dihitung penuh.
    """
    baris = _rows(
        """
        SELECT kl.id AS kelas_id, kl.kode_kelas, kl.hari, kl.jam_mulai, kl.jam_selesai, kl.ruang,
               mk.kode AS mk_kode, mk.nama AS mk_nama, mk.jenis, mk.sks, mk.semester_paket,
               q.kuota, q.terisi, fn_prasyarat_terpenuhi(%s, mk.kode) AS prasyarat_ok,
               (SELECT GROUP_CONCAT(CONCAT(pr.nama, ' (min. ', p.nilai_minimal, ')') SEPARATOR ', ')
                FROM prasyarat_mk p JOIN mata_kuliah pr ON pr.kode = p.prasyarat_id
                WHERE p.mata_kuliah_id = mk.kode) AS prasyarat
        FROM kelas kl
        JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
        JOIN v_kuota_kelas q ON q.kelas_id = kl.id
        WHERE kl.semester_id = %s
        ORDER BY mk.semester_paket, mk.jenis DESC, mk.kode, kl.kode_kelas
        """,
        [mhs.id, semester.id],
    )
    milik = set()
    if krs and krs.status in (Krs.Status.DIAJUKAN, Krs.Status.DISETUJUI):
        milik = set(krs.detail.values_list("kelas_id", flat=True))
    _rapikan_jadwal(baris)
    for b in baris:
        terisi = b["terisi"] - (1 if b["kelas_id"] in milik else 0)
        b["penuh"] = terisi >= b["kuota"]
        b["prasyarat_ok"] = bool(b["prasyarat_ok"])
        b["bisa"] = b["prasyarat_ok"] and not b["penuh"]
    return baris


def saran_paket(mhs: Mahasiswa, tawaran: list[dict[str, Any]]) -> set[int]:
    """Pilihan awal: kelas paket semester berikutnya yang bisa diambil (seperti paket KRS di SIAMIK)."""
    paket = semester_ke(mhs.id) + 1
    return {b["kelas_id"] for b in tawaran if b["semester_paket"] == paket and b["bisa"]}


def ajukan(mhs: Mahasiswa, semester: SemesterAkademik, kelas_ids: list[int]) -> Krs:
    """Simpan pilihan kelas lalu CALL sp_ajukan_krs, semuanya dalam SATU transaksi.

    Bila satu aturan gagal (SIGNAL), seluruh transaksi dibatalkan: KRS dan pilihan kelas kembali seperti semula.
    """
    try:
        with transaction.atomic():
            krs, _ = Krs.objects.select_for_update().get_or_create(
                mahasiswa=mhs, semester=semester, defaults={"status": Krs.Status.DRAFT})
            if krs.status not in (Krs.Status.DRAFT, Krs.Status.REVISI):
                raise KrsDitolak("KRS semester ini sudah diajukan. Tunggu keputusan dosen wali.")
            pilihan = set(kelas_ids)
            KrsDetail.objects.filter(krs=krs).exclude(kelas_id__in=pilihan).delete()
            ada = set(KrsDetail.objects.filter(krs=krs).values_list("kelas_id", flat=True))
            KrsDetail.objects.bulk_create([KrsDetail(krs=krs, kelas_id=k) for k in pilihan - ada])
            with connection.cursor() as cursor:
                cursor.execute("CALL sp_ajukan_krs(%s)", [krs.pk])
    except DatabaseError as err:
        raise KrsDitolak(pesan_db(err)) from err
    krs.refresh_from_db()
    return krs


def batalkan_pengajuan(krs: Krs) -> None:
    """Mahasiswa menarik pengajuan yang belum diputuskan (DIAJUKAN -> DRAFT), mis. ingin mengganti kelas."""
    try:
        with transaction.atomic():
            n = Krs.objects.filter(pk=krs.pk, status=Krs.Status.DIAJUKAN).update(status=Krs.Status.DRAFT)
    except DatabaseError as err:
        raise KrsDitolak(pesan_db(err)) from err
    if not n:
        raise KrsDitolak("KRS sudah diputuskan dosen wali, tidak bisa ditarik.")


def detail_krs(krs: Krs) -> list[dict[str, Any]]:
    baris = _rows(
        """
        SELECT kl.id AS kelas_id, kl.kode_kelas, kl.hari, kl.jam_mulai, kl.jam_selesai, kl.ruang,
               mk.kode AS mk_kode, mk.nama AS mk_nama, mk.jenis, mk.sks,
               (SELECT GROUP_CONCAT(CONCAT(COALESCE(d.gelar_depan, ''), IF(d.gelar_depan <> '', ' ', ''), d.nama,
                                           IF(d.gelar_belakang <> '', CONCAT(', ', d.gelar_belakang), ''))
                                    ORDER BY kd2.peran DESC SEPARATOR '; ')
                FROM kelas_dosen kd2 JOIN dosen d ON d.id = kd2.dosen_id WHERE kd2.kelas_id = kl.id) AS dosen
        FROM krs_detail kd
        JOIN kelas kl ON kl.id = kd.kelas_id
        JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
        WHERE kd.krs_id = %s
        ORDER BY kl.hari, kl.jam_mulai
        """,
        [krs.pk],
    )
    _rapikan_jadwal(baris)
    return baris


# ---------------------------------------------------------------- dosen wali
def putuskan(krs: Krs, dosen: Dosen, keputusan: str, catatan: str) -> None:
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("CALL sp_putuskan_krs(%s, %s, %s, %s)", [krs.pk, dosen.pk, keputusan, catatan])
    except DatabaseError as err:
        raise KrsDitolak(pesan_db(err)) from err


def mk_bermasalah(mahasiswa_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    if not mahasiswa_ids:
        return {}
    tanda = ", ".join(["%s"] * len(mahasiswa_ids))
    hasil: dict[int, list[dict[str, Any]]] = {}
    for b in _rows(f"SELECT * FROM v_mk_bermasalah WHERE mahasiswa_id IN ({tanda}) ORDER BY semester_kode, mk_kode",
                   list(mahasiswa_ids)):
        hasil.setdefault(b["mahasiswa_id"], []).append(b)
    return hasil
