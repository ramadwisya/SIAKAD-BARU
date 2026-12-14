"""Domain email instansi disesuaikan dengan proposal (Subbab 2.1):
mahasiswa @student, dosen @lecturer, admin/staf @admin.upnjatim.ac.id.

Ditulis tangan karena data lama harus diganti dulu sebelum CHECK baru dipasang
(MySQL memeriksa CHECK terhadap seluruh baris saat constraint ditambahkan).
"""
from django.db import migrations, models
from django.db.models import Q, Value
from django.db.models.functions import Replace

GANTI = [
    ("mahasiswa", "@mahasiswa.upnjatim.ac.id", "@student.upnjatim.ac.id"),
    ("dosen", "@dosen.upnjatim.ac.id", "@lecturer.upnjatim.ac.id"),
    ("staf", "@staf.upnjatim.ac.id", "@admin.upnjatim.ac.id"),
]


def _ganti(apps, arah):
    Akun = apps.get_model("akun", "Akun")
    for model, lama, baru in GANTI:
        dari, ke = (lama, baru) if arah == "maju" else (baru, lama)
        apps.get_model("master", model).objects.filter(email__iendswith=dari).update(
            email=Replace("email", Value(dari), Value(ke))
        )
        Akun.objects.filter(email__iendswith=dari).update(email=Replace("email", Value(dari), Value(ke)))


def maju(apps, schema_editor):
    _ganti(apps, "maju")


def mundur(apps, schema_editor):
    _ganti(apps, "mundur")


class Migration(migrations.Migration):
    dependencies = [
        ("master", "0001_initial"),
        ("akun", "0001_initial"),
    ]

    operations = [
        migrations.RemoveConstraint(model_name="mahasiswa", name="ck_mahasiswa_email"),
        migrations.RemoveConstraint(model_name="dosen", name="ck_dosen_email"),
        migrations.RemoveConstraint(model_name="staf", name="ck_staf_email"),
        migrations.RunPython(maju, mundur),
        migrations.AddConstraint(
            model_name="mahasiswa",
            constraint=models.CheckConstraint(condition=Q(email__iendswith="@student.upnjatim.ac.id"), name="ck_mahasiswa_email"),
        ),
        migrations.AddConstraint(
            model_name="dosen",
            constraint=models.CheckConstraint(condition=Q(email__iendswith="@lecturer.upnjatim.ac.id"), name="ck_dosen_email"),
        ),
        migrations.AddConstraint(
            model_name="staf",
            constraint=models.CheckConstraint(condition=Q(email__iendswith="@admin.upnjatim.ac.id"), name="ck_staf_email"),
        ),
    ]
