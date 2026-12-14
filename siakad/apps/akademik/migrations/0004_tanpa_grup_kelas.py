"""Tabel grup_kelas (relasi 1:1 dengan kelas) digabung ke kolom kelas.grup_*. Isinya dipindah dulu.

Ditulis tangan (setara makemigrations) agar nama dan urutannya tetap.
"""
from django.db import migrations


def pindah_grup(apps, schema_editor):
    GrupKelas = apps.get_model("akademik", "GrupKelas")
    Kelas = apps.get_model("master", "Kelas")
    for g in GrupKelas.objects.all():
        Kelas.objects.filter(pk=g.kelas_id).update(
            grup_qr=g.qr.name if g.qr else "", grup_tautan=g.tautan, grup_catatan=g.catatan,
            grup_diperbarui_at=g.diperbarui_at,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("akademik", "0003_grup_kelas_catatan_dosen"),
        ("master", "0004_tiga_peran"),
    ]

    operations = [
        migrations.RunPython(pindah_grup, migrations.RunPython.noop),
        migrations.DeleteModel(name="GrupKelas"),
    ]
