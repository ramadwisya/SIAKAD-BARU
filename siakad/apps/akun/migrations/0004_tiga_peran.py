"""Tiga peran (Superadmin, Dosen, Mahasiswa): akun tidak lagi terhubung ke tabel staf.

CHECK ck_akun_satu_identitas (dipasang lewat sql/mysql/01_tabel.sql) versi lama memakai kolom staf_id,
sehingga harus dilepas dulu sebelum kolomnya dihapus, lalu dipasang lagi untuk dua identitas.
Ditulis tangan (setara makemigrations) agar nama dan urutannya tetap.
"""
from django.db import migrations

CHECK_BARU = ("ALTER TABLE akun ADD CONSTRAINT ck_akun_satu_identitas "
              "CHECK ((mahasiswa_id IS NOT NULL) + (dosen_id IS NOT NULL) <= 1)")


def lepas_check(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    with schema_editor.connection.cursor() as c:
        c.execute("SELECT COUNT(*) FROM information_schema.table_constraints "
                  "WHERE table_schema = DATABASE() AND table_name = 'akun' "
                  "AND constraint_name = 'ck_akun_satu_identitas'")
        ada = c.fetchone()[0]
    if ada:
        schema_editor.execute("ALTER TABLE akun DROP CHECK ck_akun_satu_identitas", params=None)


def pasang_check(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    schema_editor.execute(CHECK_BARU, params=None)


class Migration(migrations.Migration):
    # MySQL tidak bisa rollback DDL; RunPython berisi DROP/ALTER tidak boleh di dalam transaksi.
    atomic = False

    dependencies = [
        ("akun", "0003_tanpa_aktivasi"),
        ("dbobjects", "0005_objek_krs"),  # CHECK lama dibuat di sana; harus sudah ada sebelum dilepas
    ]

    operations = [
        migrations.RunPython(lepas_check, migrations.RunPython.noop),
        migrations.RemoveField(model_name="akun", name="staf"),
        migrations.RunPython(pasang_check, lepas_check),
    ]
