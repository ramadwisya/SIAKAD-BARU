"""Memasang objek SQL modul Akademik (LMS) tahap 1: view peserta & rekap presensi, function kelayakan ujian,
trigger presensi. Lihat sql/mysql/06_akademik.sql.

Ditulis tangan. Dependensi ("akademik", "__first__") membuat migration ini berjalan setelah tabel
topik/materi/pertemuan/presensi dibuat oleh `makemigrations` + `migrate`.
"""
from django.db import migrations

from apps.dbobjects.sql_loader import (
    FILE_HAPUS_AKADEMIK,
    FILE_PASANG_AKADEMIK,
    statement_hapus,
    statement_pasang,
)

TABEL_WAJIB = {"pertemuan", "presensi", "krs", "krs_detail", "mahasiswa", "audit_log", "pengaturan_akademik"}


def pasang(apps, schema_editor):
    koneksi = schema_editor.connection
    if koneksi.vendor != "mysql":
        return
    kurang = TABEL_WAJIB - set(koneksi.introspection.table_names())
    if kurang:
        raise RuntimeError(
            f"Tabel belum ada: {sorted(kurang)}. Jalankan `python manage.py makemigrations akademik` dulu, lalu migrate."
        )
    # Bersihkan dulu sisa pemasangan yang mungkin gagal di tengah (DDL MySQL tidak bisa di-rollback),
    # sehingga migrate bisa diulang setelah error diperbaiki.
    for sql in statement_hapus(FILE_HAPUS_AKADEMIK) + statement_pasang(FILE_PASANG_AKADEMIK):
        schema_editor.execute(sql, params=None)


def hapus(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for sql in statement_hapus(FILE_HAPUS_AKADEMIK):
        schema_editor.execute(sql, params=None)


class Migration(migrations.Migration):
    atomic = False  # DDL MySQL tidak transaksional

    dependencies = [
        ("dbobjects", "0001_objek_sql"),
        ("akademik", "__first__"),
    ]

    operations = [migrations.RunPython(pasang, hapus)]
