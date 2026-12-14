"""Query baca ke view/function SQL. Semua query di sini parameterized (aman dari SQL injection)."""
from __future__ import annotations

from typing import Any

from django.db import connection


def _dict_rows(sql: str, params: list[Any]) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        kolom = [c[0] for c in cursor.description]
        return [dict(zip(kolom, baris)) for baris in cursor.fetchall()]


def ringkasan_mahasiswa(mahasiswa_id: int) -> dict[str, Any] | None:
    rows = _dict_rows(
        "SELECT semester_ke, ipk, sks_lulus FROM v_ringkasan_mahasiswa WHERE mahasiswa_id = %s",
        [mahasiswa_id],
    )
    return rows[0] if rows else None


def ips_per_semester(mahasiswa_id: int) -> list[dict[str, Any]]:
    return _dict_rows(
        """
        SELECT semester_kode, tahun_ajaran, jenis, sks_diambil, sks_lulus, ips
        FROM v_ips_semester
        WHERE mahasiswa_id = %s
        ORDER BY semester_kode
        """,
        [mahasiswa_id],
    )


def distribusi_huruf(mahasiswa_id: int) -> list[dict[str, Any]]:
    return _dict_rows(
        """
        SELECT semester_kode, huruf, jumlah
        FROM v_distribusi_huruf
        WHERE mahasiswa_id = %s
        ORDER BY semester_kode, huruf
        """,
        [mahasiswa_id],
    )


def status_registrasi(mahasiswa_id: int, semester_id: int) -> dict[str, Any] | None:
    rows = _dict_rows(
        """
        SELECT status_ukt, status_krs, nominal, no_va, jatuh_tempo, boleh_cetak_bukti
        FROM v_status_registrasi
        WHERE mahasiswa_id = %s AND semester_id = %s
        """,
        [mahasiswa_id, semester_id],
    )
    return rows[0] if rows else None
