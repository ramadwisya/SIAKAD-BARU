"""Memasang objek SQL lanjut (generated column, CHECK, function, view, procedure, trigger).

Migration ini ditulis tangan. Dependensi `__first__` membuatnya selalu berjalan SETELAH
migration awal app lain, dan tetap aman ketika `makemigrations` dijalankan pertama kali
(saat app lain belum punya migration sama sekali).
"""
from django.db import migrations

from apps.dbobjects.sql_loader import statement_hapus, statement_pasang

TABEL_WAJIB = {"nilai", "nilai_komponen", "pembayaran", "tagihan_ukt", "semester_akademik", "akun", "audit_log"}


def pasang(apps, schema_editor):
    koneksi = schema_editor.connection
    if koneksi.vendor != "mysql":
        return  # objek SQL ini khusus MySQL
    kurang = TABEL_WAJIB - set(koneksi.introspection.table_names())
    if kurang:
        raise RuntimeError(
            f"Tabel belum ada: {sorted(kurang)}. Jalankan `python manage.py makemigrations` dulu, lalu migrate."
        )
    for sql in statement_pasang():
        schema_editor.execute(sql, params=None)


def hapus(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for sql in statement_hapus():
        schema_editor.execute(sql, params=None)


class Migration(migrations.Migration):
    atomic = False  # DDL MySQL tidak transaksional

    dependencies = [
        ("core", "__first__"),
        ("master", "__first__"),
        ("akun", "__first__"),
        ("administrasi", "__first__"),
        ("keuangan", "__first__"),
        ("pengumuman", "__first__"),
        ("notifikasi", "__first__"),
    ]

    operations = [migrations.RunPython(pasang, hapus)]
