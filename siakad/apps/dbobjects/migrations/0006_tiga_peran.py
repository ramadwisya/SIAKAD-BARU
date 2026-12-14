"""Ganti objek SQL yang merujuk tabel yang dihapus (staf, cicilan_ukt, pengajuan_keringanan,
riwayat_status_mahasiswa). Isi SQL tetap dibaca dari file di sql/mysql (satu sumber).

- fn_semester_ke: tanpa riwayat cuti      - fn_boleh_krs: cukup UKT lunas
- trg_pembayaran_bi/ai: tanpa cicilan     - sp_ajukan_krs: pesan galat tanpa cicilan
Aman dijalankan di database baru maupun lama (DROP IF EXISTS lalu CREATE).
"""
from django.db import migrations

from apps.dbobjects.sql_loader import statement_objek

OBJEK = [
    ("FUNCTION", "fn_semester_ke", "02_fungsi.sql"),
    ("FUNCTION", "fn_boleh_krs", "02_fungsi.sql"),
    ("TRIGGER", "trg_pembayaran_bi", "05_trigger.sql"),
    ("TRIGGER", "trg_pembayaran_ai", "05_trigger.sql"),
    ("PROCEDURE", "sp_ajukan_krs", "09_krs.sql"),
]


def pasang(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for jenis, nama, berkas in OBJEK:
        schema_editor.execute(f"DROP {jenis} IF EXISTS {nama}", params=None)
        schema_editor.execute(statement_objek(berkas, nama), params=None)


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("dbobjects", "0005_objek_krs"),
        ("akun", "0004_tiga_peran"),
        ("keuangan", "0002_tanpa_cicilan"),
        ("master", "0004_tiga_peran"),
        ("akademik", "0004_tanpa_grup_kelas"),
    ]

    operations = [migrations.RunPython(pasang, migrations.RunPython.noop)]
