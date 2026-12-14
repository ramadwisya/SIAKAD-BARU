"""Catatan dosen pada pengumpulan tugas + QR grup WhatsApp kelas (tab Forum).

Ditulis tangan (setara hasil makemigrations) agar nama dan urutannya tetap.
"""
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models

import apps.akademik.models


class Migration(migrations.Migration):

    dependencies = [
        ("akademik", "0002_tugas"),
        ("master", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="pengumpulantugas",
            name="catatan_dosen",
            field=models.TextField(blank=True, default="",
                                   help_text="Umpan balik dosen untuk mahasiswa (tampil di halaman tugas)."),
            preserve_default=False,
        ),
        migrations.CreateModel(
            name="GrupKelas",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("qr", models.FileField(
                    blank=True, max_length=255, upload_to=apps.akademik.models._lokasi_qr,
                    validators=[django.core.validators.FileExtensionValidator(["png", "jpg", "jpeg", "webp"])])),
                ("tautan", models.URLField(blank=True)),
                ("catatan", models.CharField(blank=True, max_length=200)),
                ("diperbarui_at", models.DateTimeField(auto_now=True)),
                ("diperbarui_oleh", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="+", to="master.dosen")),
                ("kelas", models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE, related_name="grup", to="master.kelas")),
            ],
            options={"verbose_name_plural": "grup kelas", "db_table": "grup_kelas"},
        ),
    ]
