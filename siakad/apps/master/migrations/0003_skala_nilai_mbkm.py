"""Parameter penilaian prodi: D = 50-54,99 dan E = 0-49,99 (sebelumnya D = 40-54,99, E = 0-39,99).

Migration data (ditulis tangan). Hanya mengubah tabel skala_nilai pada database yang sudah berisi data;
database baru diisi seed_data dengan skala yang sama.

Nilai yang SUDAH dikunci tidak dihitung ulang: perubahan skala berlaku untuk penghitungan berikutnya
(trigger trg_nilai_bi/bu membaca skala_nilai setiap kali nilai_angka berubah). Itu disengaja, sama seperti
aturan akademik yang tidak berlaku surut.
"""
from decimal import Decimal

from django.db import migrations

SKALA_BARU = {  # huruf: (batas_bawah, batas_atas)
    "A": ("85", "100"), "A-": ("80", "84.99"), "B+": ("75", "79.99"), "B": ("70", "74.99"),
    "B-": ("65", "69.99"), "C+": ("60", "64.99"), "C": ("55", "59.99"), "D": ("50", "54.99"), "E": ("0", "49.99"),
}
SKALA_LAMA = {"D": ("40", "54.99"), "E": ("0", "39.99")}


def _terapkan(apps, skala):
    SkalaNilai = apps.get_model("master", "SkalaNilai")
    for huruf, (bawah, atas) in skala.items():
        SkalaNilai.objects.filter(huruf=huruf).update(batas_bawah=Decimal(bawah), batas_atas=Decimal(atas))


def maju(apps, schema_editor):
    _terapkan(apps, SKALA_BARU)


def mundur(apps, schema_editor):
    _terapkan(apps, SKALA_LAMA)


class Migration(migrations.Migration):

    dependencies = [("master", "0002_domain_email_proposal")]

    operations = [migrations.RunPython(maju, mundur)]
