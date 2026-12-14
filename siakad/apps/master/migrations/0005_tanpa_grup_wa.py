"""Forum / grup WhatsApp kelas dihapus: kolom kelas.grup_* dibuang, file QR yang pernah diunggah ikut dihapus.
Ditulis tangan (setara makemigrations) agar nama dan urutannya tetap.
"""
from django.core.files.storage import default_storage
from django.db import migrations


def hapus_file_qr(apps, schema_editor):
    Kelas = apps.get_model("master", "Kelas")
    for nama in Kelas.objects.exclude(grup_qr="").values_list("grup_qr", flat=True):
        try:
            default_storage.delete(nama)
        except OSError:
            pass  # file sudah tidak ada / terkunci: abaikan, kolomnya tetap dihapus


class Migration(migrations.Migration):

    dependencies = [
        ("master", "0004_tiga_peran"),
        ("akademik", "0004_tanpa_grup_kelas"),
    ]

    operations = [
        migrations.RunPython(hapus_file_qr, migrations.RunPython.noop),
        migrations.RemoveField(model_name="kelas", name="grup_qr"),
        migrations.RemoveField(model_name="kelas", name="grup_tautan"),
        migrations.RemoveField(model_name="kelas", name="grup_catatan"),
        migrations.RemoveField(model_name="kelas", name="grup_diperbarui_at"),
    ]
