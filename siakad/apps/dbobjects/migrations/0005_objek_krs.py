"""Memasang objek SQL tahap 3-5 (sql/mysql/09_krs.sql): KRS (sp_ajukan_krs, sp_putuskan_krs, trigger status
+ audit), kuota kelas, KHS per semester dengan label tren, transkrip bermasalah untuk perwalian.

Ditulis tangan. Tidak ada tabel baru: semua tabel (krs, krs_detail, nilai, tagihan_ukt, ...) sudah ada.
"""
from django.db import migrations

from apps.dbobjects.sql_loader import FILE_HAPUS_KRS, FILE_PASANG_KRS, statement_hapus, statement_pasang


def pasang(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for sql in statement_hapus(FILE_HAPUS_KRS) + statement_pasang(FILE_PASANG_KRS):
        schema_editor.execute(sql, params=None)


def hapus(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for sql in statement_hapus(FILE_HAPUS_KRS):
        schema_editor.execute(sql, params=None)


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("dbobjects", "0004_objek_tugas")]

    operations = [migrations.RunPython(pasang, hapus)]
