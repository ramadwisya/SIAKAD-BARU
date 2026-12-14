"""Membaca file .sql di folder sql/mysql dan memecahnya menjadi statement.

Pemisah statement adalah baris yang isinya persis `-- @@`. Kita tidak memecah di titik koma
karena body function/procedure/trigger berisi banyak titik koma (inilah alasan klien mysql
memakai DELIMITER; Django mengirim statement satu per satu sehingga DELIMITER tidak diperlukan).
"""
from __future__ import annotations

from pathlib import Path

SQL_DIR = Path(__file__).resolve().parents[2] / "sql" / "mysql"
PEMISAH = "-- @@"
# Tahap inti (migration 0001) dan tahap Akademik/LMS (migration 0002) dipisah, karena objek LMS
# membutuhkan tabel app akademik yang dibuat belakangan.
FILE_PASANG = ["01_tabel.sql", "02_fungsi.sql", "03_view.sql", "04_prosedur.sql", "05_trigger.sql"]
FILE_HAPUS = ["99_hapus.sql"]
FILE_PASANG_AKADEMIK = ["06_akademik.sql"]
FILE_HAPUS_AKADEMIK = ["98_hapus_akademik.sql"]
FILE_PASANG_ANALITIK = ["07_analitik.sql"]
FILE_HAPUS_ANALITIK = ["97_hapus_analitik.sql"]
FILE_PASANG_TUGAS = ["08_tugas.sql"]
FILE_HAPUS_TUGAS = ["96_hapus_tugas.sql"]
FILE_PASANG_KRS = ["09_krs.sql"]
FILE_HAPUS_KRS = ["95_hapus_krs.sql"]


def _hanya_komentar(blok: str) -> bool:
    return all(not baris.strip() or baris.strip().startswith("--") for baris in blok.splitlines())


def baca_statement(nama_file: str) -> list[str]:
    teks = (SQL_DIR / nama_file).read_text(encoding="utf-8")
    hasil: list[str] = []
    blok: list[str] = []
    for baris in teks.splitlines():
        if baris.strip() == PEMISAH:
            hasil.append("\n".join(blok))
            blok = []
        else:
            blok.append(baris)
    hasil.append("\n".join(blok))
    return [_buang_komentar_awal(s) for s in hasil if s.strip() and not _hanya_komentar(s)]


def _buang_komentar_awal(blok: str) -> str:
    """Hapus baris komentar/baris kosong di AWAL statement; komentar di dalam body dibiarkan."""
    baris = blok.strip().splitlines()
    while baris and (not baris[0].strip() or baris[0].strip().startswith("--")):
        baris.pop(0)
    return "\n".join(baris).strip()


def statement_pasang(files: list[str] | None = None) -> list[str]:
    return [s for f in (files or FILE_PASANG) for s in baca_statement(f)]


def statement_hapus(files: list[str] | None = None) -> list[str]:
    return [s for f in (files or FILE_HAPUS) for s in baca_statement(f)]


def statement_objek(nama_file: str, nama_objek: str) -> str:
    """Statement CREATE untuk satu objek (function/procedure/trigger/view) dari sebuah file .sql.

    Dipakai migration yang hanya mengganti beberapa objek, agar isi SQL tetap satu sumber (file .sql).
    """
    import re

    pola = re.compile(rf"^CREATE\s+(?:OR\s+REPLACE\s+)?(FUNCTION|PROCEDURE|TRIGGER|VIEW|EVENT)\s+`?{nama_objek}`?\b",
                      re.IGNORECASE)
    for s in baca_statement(nama_file):
        if pola.match(s):
            return s
    raise LookupError(f"{nama_objek} tidak ditemukan di {nama_file}")
