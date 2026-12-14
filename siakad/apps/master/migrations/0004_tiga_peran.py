"""Tiga peran: hapus tabel staf, jabatan_dosen, riwayat_status_mahasiswa; Kaprodi jadi prodi.kaprodi;
grup WhatsApp kelas pindah menjadi kolom kelas.grup_* (sebelumnya tabel grup_kelas, relasi 1:1).

Data jabatan Kaprodi yang masih berlaku dipindah ke prodi.kaprodi sebelum tabelnya dihapus.
Ditulis tangan (setara makemigrations) agar nama dan urutannya tetap.
"""
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models

import apps.master.models


def pindah_kaprodi(apps, schema_editor):
    Jabatan = apps.get_model("master", "JabatanDosen")
    Prodi = apps.get_model("master", "Prodi")
    for j in Jabatan.objects.filter(jabatan="KAPRODI", selesai__isnull=True).order_by("mulai"):
        Prodi.objects.filter(pk=j.prodi_id).update(kaprodi_id=j.dosen_id)


class Migration(migrations.Migration):

    dependencies = [
        ("master", "0003_skala_nilai_mbkm"),
        ("akun", "0004_tiga_peran"),
        ("keuangan", "0002_tanpa_cicilan"),
    ]

    operations = [
        migrations.AddField(
            model_name="prodi",
            name="kaprodi",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="+", to="master.dosen"),
        ),
        migrations.RunPython(pindah_kaprodi, migrations.RunPython.noop),
        migrations.DeleteModel(name="JabatanDosen"),
        migrations.DeleteModel(name="Staf"),
        migrations.DeleteModel(name="RiwayatStatusMahasiswa"),
        migrations.AddField(
            model_name="kelas",
            name="grup_qr",
            field=models.FileField(blank=True, max_length=255, upload_to=apps.master.models._lokasi_qr_grup,
                                   validators=[django.core.validators.FileExtensionValidator(
                                       ["png", "jpg", "jpeg", "webp"])]),
        ),
        migrations.AddField(
            model_name="kelas",
            name="grup_tautan",
            field=models.URLField(blank=True),
        ),
        migrations.AddField(
            model_name="kelas",
            name="grup_catatan",
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name="kelas",
            name="grup_diperbarui_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
