"""Blokir IP: lebih dari 3 kali gagal login dari satu IP -> diblokir 15 menit (proposal 2.1 Login).

Ditulis tangan (setara hasil makemigrations) agar nama dan urutannya tetap.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("akun", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="BlokirIp",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ip", models.GenericIPAddressField(unique=True)),
                ("gagal", models.PositiveSmallIntegerField(default=0)),
                ("gagal_terakhir", models.DateTimeField(blank=True, null=True)),
                ("diblokir_sampai", models.DateTimeField(blank=True, null=True)),
            ],
            options={"verbose_name": "blokir IP", "verbose_name_plural": "blokir IP", "db_table": "blokir_ip"},
        ),
    ]
