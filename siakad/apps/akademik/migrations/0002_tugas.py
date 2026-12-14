"""Tahap 2: tabel tugas, pengumpulan_tugas, aturan_pengingat, notifikasi_tugas.

Ditulis tangan (setara hasil makemigrations) agar namanya tetap, karena migration
dbobjects 0004_objek_tugas bergantung pada migration ini. Setelah migrate,
`python manage.py makemigrations` seharusnya menjawab "No changes detected".
"""
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models

import apps.akademik.models

EKSTENSI = ["pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "csv", "ipynb", "py", "r", "sql", "txt", "md",
            "zip", "png", "jpg", "jpeg"]


class Migration(migrations.Migration):

    dependencies = [
        ("akademik", "0001_initial"),
        ("master", "0001_initial"),
        ("notifikasi", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="AturanPengingat",
            fields=[
                ("kode", models.CharField(max_length=10, primary_key=True, serialize=False)),
                ("label", models.CharField(max_length=60)),
                ("jam_sebelum", models.PositiveSmallIntegerField()),
                ("aktif", models.BooleanField(default=True)),
            ],
            options={
                "verbose_name_plural": "aturan pengingat",
                "db_table": "aturan_pengingat",
                "ordering": ["-jam_sebelum"],
                "constraints": [models.CheckConstraint(condition=models.Q(("jam_sebelum__gt", 0)), name="ck_aturan_jam")],
            },
        ),
        migrations.CreateModel(
            name="Tugas",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("judul", models.CharField(max_length=150)),
                ("deskripsi", models.TextField(blank=True)),
                ("lampiran", models.FileField(
                    blank=True, max_length=255, upload_to=apps.akademik.models._lokasi_lampiran_tugas,
                    validators=[django.core.validators.FileExtensionValidator(EKSTENSI)])),
                ("tenggat", models.DateTimeField()),
                ("terima_terlambat", models.BooleanField(default=False)),
                ("dibuat_at", models.DateTimeField(auto_now_add=True)),
                ("dibuat_oleh", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                    related_name="tugas_dibuat", to="master.dosen")),
                ("kelas", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE, related_name="tugas", to="master.kelas")),
            ],
            options={
                "verbose_name_plural": "tugas",
                "db_table": "tugas",
                "ordering": ["tenggat"],
                "indexes": [models.Index(fields=["kelas", "tenggat"], name="ix_tugas_kelas_tenggat")],
            },
        ),
        migrations.CreateModel(
            name="PengumpulanTugas",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("file", models.FileField(
                    max_length=255, upload_to=apps.akademik.models._lokasi_jawaban,
                    validators=[django.core.validators.FileExtensionValidator(EKSTENSI)])),
                ("catatan", models.TextField(blank=True)),
                ("dikumpulkan_at", models.DateTimeField()),
                ("terlambat", models.BooleanField(default=False)),
                ("nilai", models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True)),
                ("dinilai_at", models.DateTimeField(blank=True, null=True)),
                ("dinilai_oleh", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                    related_name="+", to="master.dosen")),
                ("mahasiswa", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE, related_name="pengumpulan_tugas",
                    to="master.mahasiswa")),
                ("tugas", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE, related_name="pengumpulan", to="akademik.tugas")),
            ],
            options={
                "verbose_name_plural": "pengumpulan tugas",
                "db_table": "pengumpulan_tugas",
                "constraints": [
                    models.UniqueConstraint(fields=("tugas", "mahasiswa"), name="uq_pengumpulan"),
                    models.CheckConstraint(
                        condition=models.Q(("nilai__isnull", True), models.Q(("nilai__gte", 0), ("nilai__lte", 100)),
                                           _connector="OR"),
                        name="ck_pengumpulan_nilai"),
                ],
            },
        ),
        migrations.CreateModel(
            name="NotifikasiTugas",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kode_trigger", models.CharField(max_length=12)),
                ("dibuat_at", models.DateTimeField()),
                ("mahasiswa", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE, related_name="notifikasi_tugas",
                    to="master.mahasiswa")),
                ("notifikasi", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="+", to="notifikasi.notifikasi")),
                ("tugas", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE, related_name="notifikasi_tugas",
                    to="akademik.tugas")),
            ],
            options={
                "verbose_name_plural": "notifikasi tugas",
                "db_table": "notifikasi_tugas",
                "constraints": [
                    models.UniqueConstraint(fields=("tugas", "mahasiswa", "kode_trigger"), name="uq_notifikasi_tugas"),
                ],
            },
        ),
    ]
