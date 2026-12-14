"""Alur aktivasi dihapus: setiap akun langsung aktif dengan password awalnya sendiri.

1. Pilihan OtpToken.tujuan tinggal RESET (lupa password). Baris lama bertujuan AKTIVASI dihapus.
2. Grup "Akun Demo" dibuat sebagai penanda akun demo untuk perintah seed. Sebelumnya seed memakai
   is_active sebagai penanda, padahal sekarang semua akun aktif. Akun demo dikenali dari waktu
   aktivasinya: seed_data mengaktifkan kelima akun demo pada detik yang sama, lebih awal daripada akun
   yang diaktivasi sendiri lewat OTP. Akun hasil aktivasi OTP tetap memakai password buatan pemiliknya.
   Akun lain diaktifkan oleh `python manage.py password_akun`, bukan oleh migration ini, agar password
   awalnya bisa langsung dicetak.

Ditulis tangan (setara hasil makemigrations) agar nama dan urutannya tetap.
"""
from django.db import migrations, models

GRUP_DEMO = "Akun Demo"


def tandai_demo(apps, schema_editor):
    Akun = apps.get_model("akun", "Akun")
    Group = apps.get_model("auth", "Group")
    OtpToken = apps.get_model("akun", "OtpToken")
    OtpToken.objects.filter(tujuan="AKTIVASI").delete()
    grup, _ = Group.objects.get_or_create(name=GRUP_DEMO)
    relasi = Akun.groups.through
    aktif = Akun.objects.filter(is_active=True, is_superuser=False, diaktivasi_at__isnull=False)
    pertama = aktif.order_by("diaktivasi_at").values_list("diaktivasi_at", flat=True).first()
    ids = aktif.filter(diaktivasi_at=pertama).values_list("pk", flat=True) if pertama else []
    relasi.objects.bulk_create([relasi(akun_id=pk, group_id=grup.pk) for pk in ids], ignore_conflicts=True)


def hapus_tanda(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name=GRUP_DEMO).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("akun", "0002_blokir_ip"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.AlterField(
            model_name="otptoken",
            name="tujuan",
            field=models.CharField(choices=[("RESET", "Reset password")], max_length=8),
        ),
        migrations.RunPython(tandai_demo, hapus_tanda),
    ]
