"""Nilai akhir = Tugas 30% + ETS 35% + EAS 35% (Kuis dihapus) dan fitur mahasiswa berisiko dihapus.

Objek SQL (isi tetap dibaca dari file di sql/mysql, satu sumber):
- sp_hitung_nilai_akhir : butuh 3 komponen (dulu 4)
- sp_set_bobot_prodi    : 3 parameter (Tugas, ETS, EAS); komponen lain dibuang dari bobot_komponen
- v_mahasiswa_berisiko  : DROP (fitur mahasiswa berisiko ditiadakan)

Data di database lama (database baru tidak punya data, langkah ini dilewati dengan sendirinya):
1. Bobot prodi diubah ke 30/35/35 lewat sp_set_bobot_prodi.
2. Nilai komponen KUIS dihapus, lalu nilai akhir SEMUA mata kuliah dihitung ulang dengan bobot baru,
   termasuk nilai semester lampau yang sudah dikunci (kebijakan bobot berubah, jadi IPK ikut berubah).
   Selama hitung ulang, trigger kunci/audit nilai dilepas sementara (kalau tidak, trg_nilai_bu menolak
   perubahan nilai terkunci dan trg_nilai_au mengisi audit_log dengan ribuan baris), lalu dipasang lagi.
3. Kunci pengaturan batas_nilai_risiko dihapus.
"""
from django.db import migrations

from apps.dbobjects.sql_loader import statement_objek

OBJEK = [
    ("PROCEDURE", "sp_hitung_nilai_akhir", "04_prosedur.sql"),
    ("PROCEDURE", "sp_set_bobot_prodi", "04_prosedur.sql"),
]
# Trigger yang dilepas sementara selama hitung ulang massal.
TRIGGER_SEMENTARA = [
    ("trg_nilai_bu", "05_trigger.sql"),
    ("trg_nilai_au", "05_trigger.sql"),
    ("trg_nilai_komponen_ad", "05_trigger.sql"),
]
BOBOT = (30, 35, 35)  # Tugas, ETS, EAS

HITUNG_ULANG = """
UPDATE nilai n
LEFT JOIN (
  SELECT nk.krs_detail_id,
         ROUND(CAST(SUM(bk.bobot * nk.nilai) / 100 AS DECIMAL(9,4)), 2) AS total,
         COUNT(*) AS jumlah
  FROM nilai_komponen nk
  JOIN krs_detail kd ON kd.id = nk.krs_detail_id
  JOIN krs k ON k.id = kd.krs_id
  JOIN mahasiswa m ON m.id = k.mahasiswa_id
  JOIN bobot_komponen bk ON bk.komponen = nk.komponen AND bk.prodi_id = m.prodi_id
  GROUP BY nk.krs_detail_id
) x ON x.krs_detail_id = n.krs_detail_id
SET n.nilai_angka = IF(x.jumlah = 3, x.total, NULL)
"""


def pasang(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    jalankan = lambda sql, params=None: schema_editor.execute(sql, params=params)  # noqa: E731

    jalankan("DROP VIEW IF EXISTS v_mahasiswa_berisiko")
    for jenis, nama, berkas in OBJEK:
        jalankan(f"DROP {jenis} IF EXISTS {nama}")
        jalankan(statement_objek(berkas, nama))

    with schema_editor.connection.cursor() as c:
        c.execute("SELECT DISTINCT prodi_id FROM bobot_komponen")
        prodi = [r[0] for r in c.fetchall()]
        c.execute("SELECT COUNT(*) FROM nilai_komponen")
        ada_nilai = c.fetchone()[0] > 0

    for prodi_id in prodi:
        jalankan("CALL sp_set_bobot_prodi(%s, %s, %s, %s)", [prodi_id, *BOBOT])

    if ada_nilai:
        for nama, _ in TRIGGER_SEMENTARA:
            jalankan(f"DROP TRIGGER IF EXISTS {nama}")
        try:
            jalankan("DELETE FROM nilai_komponen WHERE komponen = 'KUIS'")
            jalankan(HITUNG_ULANG)
        finally:
            for nama, berkas in TRIGGER_SEMENTARA:
                jalankan(f"DROP TRIGGER IF EXISTS {nama}")
                jalankan(statement_objek(berkas, nama))
        # Picu trg_nilai_bu tanpa mengubah angka: huruf mutu & bobot diisi ulang dari skala_nilai.
        # Angka tidak berubah, jadi kunci (BR-18) tidak menolak dan audit_log tidak bertambah.
        jalankan("UPDATE nilai SET nilai_angka = nilai_angka")

    jalankan("DELETE FROM pengaturan_akademik WHERE kunci = 'batas_nilai_risiko'")


class Migration(migrations.Migration):
    # MySQL tidak bisa rollback DDL; DROP/CREATE procedure & trigger tidak boleh di dalam transaksi.
    atomic = False

    dependencies = [
        ("dbobjects", "0006_tiga_peran"),
    ]

    operations = [migrations.RunPython(pasang, migrations.RunPython.noop)]
