"""UKT disederhanakan: tagihan + pembayaran saja (tanpa cicilan_ukt dan pengajuan_keringanan).

- Trigger pembayaran lama merujuk kolom cicilan_id, jadi dilepas dulu; versi baru dipasang
  dbobjects.0006_tiga_peran dari sql/mysql/05_trigger.sql.
- pembayaran.dicatat_oleh kini merujuk akun (Superadmin), bukan staf. Isinya dikosongkan.
- Status tagihan CICILAN dikembalikan ke BELUM.
Ditulis tangan (setara makemigrations) agar nama dan urutannya tetap.
"""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def lepas_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for nama in ("trg_pembayaran_bi", "trg_pembayaran_ai"):
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {nama}", params=None)


def tanpa_cicilan(apps, schema_editor):
    TagihanUKT = apps.get_model("keuangan", "TagihanUKT")
    TagihanUKT.objects.filter(status="CICILAN").update(status="BELUM")


class Migration(migrations.Migration):
    # MySQL tidak bisa rollback DDL; RunPython berisi DROP/ALTER tidak boleh di dalam transaksi.
    atomic = False

    dependencies = [
        ("keuangan", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("dbobjects", "0005_objek_krs"),
    ]

    operations = [
        migrations.RunPython(lepas_trigger, migrations.RunPython.noop),
        migrations.RemoveField(model_name="pembayaran", name="cicilan"),
        migrations.DeleteModel(name="CicilanUKT"),
        migrations.DeleteModel(name="PengajuanKeringanan"),
        migrations.RemoveField(model_name="pembayaran", name="dicatat_oleh"),
        migrations.AddField(
            model_name="pembayaran",
            name="dicatat_oleh",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="+", to=settings.AUTH_USER_MODEL),
        ),
        migrations.RunPython(tanpa_cicilan, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="tagihanukt",
            name="status",
            field=models.CharField(choices=[("BELUM", "Belum lunas"), ("LUNAS", "Lunas")], default="BELUM",
                                   max_length=7),
        ),
    ]
