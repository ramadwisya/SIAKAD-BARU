-- =====================================================================
-- 07_analitik.sql - objek SQL tahap 5: peringatan kehadiran, grafik kehadiran, progres studi,
-- tren IPS perwalian. (v_mahasiswa_berisiko dihapus: fitur mahasiswa berisiko ditiadakan.)
-- Dipasang oleh apps/dbobjects/migrations/0003_objek_analitik.py (setelah 06_akademik.sql).
-- Teknik yang dipamerkan: window function (SUM OVER, ROW_NUMBER, LAG), CTE rekursif, view bertingkat.
-- Angka aturan dibaca dari pengaturan_akademik lewat fn_pengaturan_int (bawaan bila kunci belum ada).
-- =====================================================================

-- Peringatan kehadiran dini: berapa kali lagi mahasiswa BOLEH absen agar tetap memenuhi syarat ujian.
--   syarat_hadir  = CEIL(min_hadir% x jumlah_pertemuan)       -> 12 dari 15
--   boleh_absen   = (hadir+izin+sakit) + sisa_pertemuan - syarat_hadir   (negatif = sudah tidak mungkin)
--   tingkat       = KRITIS (< 80%), WASPADA (< 85%), AMAN
CREATE OR REPLACE VIEW v_peringatan_hadir AS
SELECT r.kelas_id,
       r.mahasiswa_id,
       r.semester_id,
       r.pertemuan_selesai,
       r.hadir + r.izin + r.sakit AS hadir_total,
       r.alpa,
       r.persen_hadir,
       r.layak_ujian,
       a.jumlah - r.pertemuan_selesai AS sisa_pertemuan,
       CEIL(a.min_hadir * a.jumlah / 100) AS syarat_hadir,
       (r.hadir + r.izin + r.sakit) + (a.jumlah - r.pertemuan_selesai) - CEIL(a.min_hadir * a.jumlah / 100) AS boleh_absen,
       CASE
         WHEN r.persen_hadir < a.min_hadir THEN 'KRITIS'
         WHEN r.persen_hadir < a.waspada THEN 'WASPADA'
         ELSE 'AMAN'
       END AS tingkat
FROM v_rekap_presensi r
CROSS JOIN (
  SELECT COALESCE(fn_pengaturan_int('jumlah_pertemuan'), 15) AS jumlah,
         COALESCE(fn_pengaturan_int('min_hadir_ujian_persen'), 80) AS min_hadir,
         COALESCE(fn_pengaturan_int('ambang_waspada_hadir_persen'), 85) AS waspada
) a
-- @@

-- Data line chart kehadiran: persentase kumulatif dari pertemuan 1 sampai pertemuan ke-n.
-- Window function SUM() OVER (... ORDER BY pertemuan_ke) menjumlah kehadiran secara berjalan.
CREATE OR REPLACE VIEW v_presensi_kumulatif AS
SELECT x.kelas_id,
       x.mahasiswa_id,
       x.pertemuan_ke,
       x.tanggal,
       x.status,
       x.hadir_kumulatif,
       ROUND(100 * x.hadir_kumulatif / x.pertemuan_ke_urut, 1) AS persen_kumulatif
FROM (
  SELECT pk.kelas_id,
         pk.mahasiswa_id,
         pt.pertemuan_ke,
         pt.tanggal,
         COALESCE(pr.status, 'A') AS status,
         SUM(IF(pr.status IN ('H', 'I', 'S'), 1, 0))
           OVER (PARTITION BY pk.kelas_id, pk.mahasiswa_id ORDER BY pt.pertemuan_ke) AS hadir_kumulatif,
         ROW_NUMBER()
           OVER (PARTITION BY pk.kelas_id, pk.mahasiswa_id ORDER BY pt.pertemuan_ke) AS pertemuan_ke_urut
  FROM v_peserta_kelas pk
  JOIN pertemuan pt ON pt.kelas_id = pk.kelas_id AND pt.status = 'SELESAI'
  LEFT JOIN presensi pr ON pr.pertemuan_id = pt.id AND pr.mahasiswa_id = pk.mahasiswa_id
) x
-- @@

-- Rantai prasyarat berantai dengan CTE REKURSIF.
-- Contoh: Deep Learning <- Machine Learning <- Statistika Regresi <- Probabilitas <- Statistika Dasar.
-- kedalaman 1 = prasyarat langsung; jalur = urutan dari prasyarat paling dasar ke mata kuliah tujuan.
CREATE OR REPLACE VIEW v_rantai_prasyarat AS
WITH RECURSIVE rantai (mata_kuliah_id, prasyarat_id, kedalaman, jalur) AS (
  SELECT p.mata_kuliah_id,
         p.prasyarat_id,
         1,
         CAST(CONCAT(p.prasyarat_id, '>', p.mata_kuliah_id) AS CHAR(500))
  FROM prasyarat_mk p
  UNION ALL
  SELECT r.mata_kuliah_id,
         p.prasyarat_id,
         r.kedalaman + 1,
         CONCAT(p.prasyarat_id, '>', r.jalur)
  FROM rantai r
  JOIN prasyarat_mk p ON p.mata_kuliah_id = r.prasyarat_id
  WHERE r.kedalaman < 10   -- pengaman bila data prasyarat tidak sengaja melingkar
)
SELECT mata_kuliah_id, prasyarat_id, kedalaman, jalur
FROM rantai
-- @@

-- Status setiap mata kuliah kurikulum prodi untuk setiap mahasiswa:
--   LULUS (nilai terbaik lulus), ULANG (pernah diambil tapi tidak lulus),
--   DIAMBIL (ada di KRS semester aktif yang diajukan/disetujui), BELUM.
CREATE OR REPLACE VIEW v_progres_studi AS
SELECT m.id AS mahasiswa_id,
       mk.kode AS mk_kode,
       mk.nama AS mk_nama,
       mk.sks,
       mk.jenis,
       mk.semester_paket,
       t.huruf,
       CASE
         WHEN t.lulus = 1 THEN 'LULUS'
         WHEN t.lulus = 0 THEN 'ULANG'
         WHEN EXISTS (
           SELECT 1
           FROM krs k
           JOIN semester_akademik s ON s.id = k.semester_id AND s.is_aktif = 1
           JOIN krs_detail kd ON kd.krs_id = k.id
           JOIN kelas kl ON kl.id = kd.kelas_id
           WHERE k.mahasiswa_id = m.id AND kl.mata_kuliah_id = mk.kode AND k.status IN ('DIAJUKAN', 'DISETUJUI')
         ) THEN 'DIAMBIL'
         ELSE 'BELUM'
       END AS status
FROM mahasiswa m
JOIN mata_kuliah mk ON mk.prodi_id = m.prodi_id
LEFT JOIN v_transkrip t ON t.mahasiswa_id = m.id AND t.mk_kode = mk.kode
-- @@

-- Tren IPS untuk perwalian: perubahan dibanding semester sebelumnya dengan LAG(),
-- dan IPK berjalan (rata-rata tertimbang SKS sampai semester itu) dengan SUM() OVER.
-- Catatan: IPK berjalan menghitung semua pengambilan; IPK resmi (fn_ipk) memakai nilai terbaik
-- bila mata kuliah diulang, jadi keduanya bisa sedikit berbeda untuk mahasiswa yang mengulang.
CREATE OR REPLACE VIEW v_tren_ips AS
SELECT mahasiswa_id,
       semester_kode,
       tahun_ajaran,
       jenis,
       sks_diambil,
       ips,
       LAG(ips) OVER w AS ips_sebelumnya,
       ROUND(ips - LAG(ips) OVER w, 2) AS perubahan,
       ROUND(SUM(ips * sks_diambil) OVER w / SUM(sks_diambil) OVER w, 2) AS ipk_berjalan,
       ROW_NUMBER() OVER w AS semester_ke
FROM v_ips_semester
WINDOW w AS (PARTITION BY mahasiswa_id ORDER BY semester_kode)
-- @@
