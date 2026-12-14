"""Memasang objek SQL tahap 5 (sql/mysql/07_analitik.sql): peringatan kehadiran, data line chart
kehadiran, rantai prasyarat (CTE rekursif), progres studi, tren IPS (LAG), mahasiswa berisiko.

Ditulis tangan. Hanya berisi view, jadi bisa dipasang ulang dengan aman.
"""
from django.db import migrations

from apps.dbobjects.sql_loader import (
    FILE_HAPUS_ANALITIK,
    FILE_PASANG_ANALITIK,
    statement_hapus,
    statement_pasang,
)


def pasang(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for sql in statement_hapus(FILE_HAPUS_ANALITIK) + statement_pasang(FILE_PASANG_ANALITIK):
        schema_editor.execute(sql, params=None)


def hapus(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for sql in statement_hapus(FILE_HAPUS_ANALITIK):
        schema_editor.execute(sql, params=None)


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("dbobjects", "0002_objek_akademik")]

    operations = [migrations.RunPython(pasang, hapus)]
