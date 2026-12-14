"""Komponen nilai tinggal Tugas, ETS, EAS (Kuis dihapus). Hanya pilihan (choices) Django yang berubah;
kolomnya tetap VARCHAR(5). Data KUIS dihapus dan nilai dihitung ulang oleh dbobjects.0007.
Ditulis tangan (setara makemigrations) agar nama dan urutannya tetap.
"""
from django.db import migrations, models

KOMPONEN = [("TUGAS", "Tugas"), ("ETS", "ETS"), ("EAS", "EAS")]


class Migration(migrations.Migration):

    dependencies = [
        ("administrasi", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="bobotkomponen",
            name="komponen",
            field=models.CharField(choices=KOMPONEN, max_length=5),
        ),
        migrations.AlterField(
            model_name="nilaikomponen",
            name="komponen",
            field=models.CharField(choices=KOMPONEN, max_length=5),
        ),
    ]
