"""Kuis dihapus, jadi preferensi email kuis tidak dipakai lagi. Ditulis tangan (setara makemigrations)."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("notifikasi", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(model_name="preferensinotifikasi", name="email_kuis"),
    ]
