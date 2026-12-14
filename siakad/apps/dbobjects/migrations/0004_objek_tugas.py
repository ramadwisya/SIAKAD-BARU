"""Memasang objek SQL tahap 2 modul Tugas (sql/mysql/08_tugas.sql): view status tugas per mahasiswa,
procedure notifikasi + pengingat + rekap nilai tugas, EVENT pengingat tiap 15 menit, trigger
tugas/pengumpulan, dan v_mahasiswa_berisiko versi baru (kriteria tugas terlewat).

Ditulis tangan. Syarat MySQL: log_bin_trust_function_creators = 1. event_scheduler = ON agar
pengingat otomatis berjalan (tanpa itu event tetap terpasang, jalankan manual: manage.py pengingat_tugas).
"""
from django.db import migrations

from apps.dbobjects.sql_loader import (
    FILE_HAPUS_TUGAS,
    FILE_PASANG_ANALITIK,
    FILE_PASANG_TUGAS,
    statement_hapus,
    statement_pasang,
)

TABEL_WAJIB = {"tugas", "pengumpulan_tugas", "aturan_pengingat", "notifikasi_tugas", "notifikasi", "antrean_email",
               "preferensi_notifikasi", "nilai_komponen"}


def pasang(apps, schema_editor):
    koneksi = schema_editor.connection
    if koneksi.vendor != "mysql":
        return
    kurang = TABEL_WAJIB - set(koneksi.introspection.table_names())
    if kurang:
        raise RuntimeError(f"Tabel belum ada: {sorted(kurang)}. Jalankan `python manage.py migrate` untuk app akademik dulu.")
    for sql in statement_hapus(FILE_HAPUS_TUGAS) + statement_pasang(FILE_PASANG_TUGAS):
        schema_editor.execute(sql, params=None)


def hapus(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    # Buang objek tahap 2 lalu kembalikan v_mahasiswa_berisiko versi tahap 5 (07_analitik.sql).
    for sql in statement_hapus(FILE_HAPUS_TUGAS) + statement_pasang(FILE_PASANG_ANALITIK):
        schema_editor.execute(sql, params=None)


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("dbobjects", "0003_objek_analitik"),
        ("akademik", "0002_tugas"),
        ("notifikasi", "__first__"),
    ]

    operations = [migrations.RunPython(pasang, hapus)]
