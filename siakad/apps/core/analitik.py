"""Query ke view analitik tahap 5 (sql/mysql/07_analitik.sql).

Semua hitungan (persentase, boleh absen, rantai prasyarat, LAG) dikerjakan MySQL.
Python hanya mengambil baris dan menyusunnya untuk template / grafik.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from django.db import connection


def _rows(sql: str, params: list[Any] | tuple = ()) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        kolom = [c[0] for c in cursor.description]
        return [dict(zip(kolom, baris)) for baris in cursor.fetchall()]


def _angka(v: Any) -> float | None:
    """Decimal dari MySQL -> float agar bisa dikirim ke grafik (JSON)."""
    if v is None:
        return None
    return float(v) if isinstance(v, Decimal) else v


def pengaturan_int(kunci: str, bawaan: int) -> int:
    with connection.cursor() as cursor:
        cursor.execute("SELECT fn_pengaturan_int(%s)", [kunci])
        nilai = cursor.fetchone()[0]
    return int(nilai) if nilai is not None else bawaan


# ------------------------------------------------------------------ peringatan & grafik kehadiran
def peringatan_hadir(mahasiswa_id: int, semester_id: int, *, hanya_bermasalah: bool = False) -> list[dict[str, Any]]:
    syarat = "AND ph.tingkat <> 'AMAN'" if hanya_bermasalah else ""
    return _rows(
        f"""
        SELECT ph.kelas_id, ph.pertemuan_selesai, ph.hadir_total, ph.alpa, ph.persen_hadir, ph.layak_ujian,
               ph.sisa_pertemuan, ph.syarat_hadir, ph.boleh_absen, ph.tingkat,
               mk.kode AS mk_kode, mk.nama AS mk_nama, mk.sks, kl.kode_kelas
        FROM v_peringatan_hadir ph
        JOIN kelas kl ON kl.id = ph.kelas_id
        JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
        WHERE ph.mahasiswa_id = %s AND ph.semester_id = %s {syarat}
        ORDER BY ph.persen_hadir, mk.kode
        """,
        [mahasiswa_id, semester_id],
    )


def grafik_kehadiran(kelas_id: int, mahasiswa_id: int, nama_mk: str, min_hadir: int) -> dict[str, Any] | None:
    """Konfigurasi line chart (dibaca static/js/grafik.js) dari v_presensi_kumulatif."""
    baris = _rows(
        """
        SELECT pertemuan_ke, tanggal, status, persen_kumulatif
        FROM v_presensi_kumulatif
        WHERE kelas_id = %s AND mahasiswa_id = %s
        ORDER BY pertemuan_ke
        """,
        [kelas_id, mahasiswa_id],
    )
    if not baris:
        return None
    label_status = {"H": "Hadir", "I": "Izin", "S": "Sakit", "A": "Alpa"}
    return {
        "label": f"Grafik garis persentase kehadiran kumulatif {nama_mk} per pertemuan, dengan garis batas {min_hadir}%",
        "x": [f"P{b['pertemuan_ke']}" for b in baris],
        "min": 0, "max": 100, "ticks": [0, 25, 50, 75, 100], "satuan": "%", "desimal": 0,
        "ambang": min_hadir, "ambangLabel": f"syarat ujian {min_hadir}%",
        "seri": [{"nama": "Kehadiran", "data": [_angka(b["persen_kumulatif"]) for b in baris]}],
        "tip": [f"Pertemuan {b['pertemuan_ke']} · {b['tanggal']:%d/%m}" for b in baris],
        "catatan": [label_status.get(b["status"], "") for b in baris],
        "tabel": [{"ke": b["pertemuan_ke"], "tanggal": b["tanggal"], "status": label_status.get(b["status"], ""),
                   "persen": b["persen_kumulatif"]} for b in baris],
    }


# ------------------------------------------------------------------ progres studi
def progres_studi(mahasiswa_id: int) -> list[dict[str, Any]]:
    return _rows(
        """
        SELECT mk_kode, mk_nama, sks, jenis, semester_paket, huruf, status
        FROM v_progres_studi
        WHERE mahasiswa_id = %s
        ORDER BY semester_paket, jenis DESC, mk_kode
        """,
        [mahasiswa_id],
    )


def rantai_prasyarat(kode_mk: list[str]) -> dict[str, list[list[str]]]:
    """Jalur prasyarat terpanjang per mata kuliah, dari prasyarat paling dasar ke mata kuliah tujuan.

    Diambil dari v_rantai_prasyarat (CTE rekursif); hanya jalur yang titik awalnya tidak punya prasyarat lagi.
    """
    if not kode_mk:
        return {}
    tanda = ", ".join(["%s"] * len(kode_mk))
    baris = _rows(
        f"""
        SELECT r.mata_kuliah_id, r.jalur
        FROM v_rantai_prasyarat r
        WHERE r.mata_kuliah_id IN ({tanda})
          AND NOT EXISTS (SELECT 1 FROM prasyarat_mk p WHERE p.mata_kuliah_id = r.prasyarat_id)
        ORDER BY r.mata_kuliah_id, r.kedalaman DESC
        """,
        list(kode_mk),
    )
    hasil: dict[str, list[list[str]]] = defaultdict(list)
    for b in baris:
        hasil[b["mata_kuliah_id"]].append(b["jalur"].split(">"))
    return dict(hasil)


# ------------------------------------------------------------------ tren IPS (perwalian)
def tren_ips(mahasiswa_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    if not mahasiswa_ids:
        return {}
    tanda = ", ".join(["%s"] * len(mahasiswa_ids))
    baris = _rows(
        f"""
        SELECT mahasiswa_id, semester_kode, tahun_ajaran, jenis, sks_diambil, ips, ips_sebelumnya,
               perubahan, ipk_berjalan, semester_ke
        FROM v_tren_ips
        WHERE mahasiswa_id IN ({tanda})
        ORDER BY mahasiswa_id, semester_kode
        """,
        list(mahasiswa_ids),
    )
    hasil: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for b in baris:
        hasil[b["mahasiswa_id"]].append(b)
    return dict(hasil)


def grafik_tren(nama: str, baris: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "label": f"Grafik garis IPS dan IPK berjalan {nama} per semester",
        "x": [f"Sem {b['semester_ke']}" for b in baris],
        "min": 0, "max": 4, "ticks": [0, 1, 2, 3, 4], "satuan": "", "desimal": 2,
        "seri": [
            {"nama": "IPS", "data": [_angka(b["ips"]) for b in baris]},
            {"nama": "IPK", "data": [_angka(b["ipk_berjalan"]) for b in baris]},
        ],
        "tip": [f"{b['tahun_ajaran']} {b['jenis'].title()}" for b in baris],
    }
