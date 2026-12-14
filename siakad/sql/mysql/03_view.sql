-- =====================================================================
-- 03_view.sql - view untuk dashboard dan laporan
-- Hanya nilai yang sudah DIKUNCI dan KRS yang DISETUJUI yang dihitung.
-- =====================================================================

-- Nilai terbaik per mata kuliah per mahasiswa (mata kuliah yang diulang hanya dihitung sekali).
-- MySQL tidak punya DISTINCT ON, jadi memakai window function ROW_NUMBER() (MySQL 8.0+).
CREATE OR REPLACE VIEW v_transkrip AS
SELECT t.mahasiswa_id, t.mk_kode, t.mk_nama, t.jenis_mk, t.sks, t.huruf, t.bobot, t.lulus, t.semester_kode
FROM (
  SELECT k.mahasiswa_id,
         mk.kode AS mk_kode,
         mk.nama AS mk_nama,
         mk.jenis AS jenis_mk,
         mk.sks,
         n.huruf,
         n.bobot,
         sn.lulus,
         s.kode AS semester_kode,
         ROW_NUMBER() OVER (PARTITION BY k.mahasiswa_id, mk.kode ORDER BY n.bobot DESC, s.kode DESC) AS urutan
  FROM krs k
  JOIN semester_akademik s ON s.id = k.semester_id
  JOIN krs_detail kd ON kd.krs_id = k.id
  JOIN kelas kl ON kl.id = kd.kelas_id
  JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
  JOIN nilai n ON n.krs_detail_id = kd.id
  JOIN skala_nilai sn ON sn.huruf = n.huruf
  WHERE k.status = 'DISETUJUI' AND n.dikunci = 1
) t
WHERE t.urutan = 1
-- @@

-- IPS dan SKS per semester. Dipakai chart evaluasi di dashboard Administrasi.
CREATE OR REPLACE VIEW v_ips_semester AS
SELECT k.mahasiswa_id,
       k.semester_id,
       s.kode AS semester_kode,
       s.tahun_ajaran,
       s.jenis,
       SUM(mk.sks) AS sks_diambil,
       SUM(IF(sn.lulus = 1, mk.sks, 0)) AS sks_lulus,
       ROUND(SUM(n.bobot * mk.sks) / NULLIF(SUM(mk.sks), 0), 2) AS ips
FROM krs k
JOIN semester_akademik s ON s.id = k.semester_id
JOIN krs_detail kd ON kd.krs_id = k.id
JOIN kelas kl ON kl.id = kd.kelas_id
JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
JOIN nilai n ON n.krs_detail_id = kd.id
JOIN skala_nilai sn ON sn.huruf = n.huruf
WHERE k.status = 'DISETUJUI' AND n.dikunci = 1
GROUP BY k.mahasiswa_id, k.semester_id, s.kode, s.tahun_ajaran, s.jenis
-- @@

-- Distribusi huruf mutu per semester (untuk chart distribusi nilai).
CREATE OR REPLACE VIEW v_distribusi_huruf AS
SELECT k.mahasiswa_id, s.kode AS semester_kode, n.huruf, COUNT(*) AS jumlah
FROM krs k
JOIN semester_akademik s ON s.id = k.semester_id
JOIN krs_detail kd ON kd.krs_id = k.id
JOIN nilai n ON n.krs_detail_id = kd.id
WHERE k.status = 'DISETUJUI' AND n.dikunci = 1 AND n.huruf IS NOT NULL
GROUP BY k.mahasiswa_id, s.kode, n.huruf
-- @@

-- BR-21: status registrasi per semester. Bukti registrasi boleh dicetak jika UKT Lunas dan KRS Disetujui.
CREATE OR REPLACE VIEW v_status_registrasi AS
SELECT t.mahasiswa_id,
       t.semester_id,
       s.kode AS semester_kode,
       t.id AS tagihan_id,
       t.nominal,
       t.no_va,
       t.jatuh_tempo,
       t.status AS status_ukt,
       k.status AS status_krs,
       IF(t.status = 'LUNAS' AND k.status = 'DISETUJUI', 1, 0) AS boleh_cetak_bukti
FROM tagihan_ukt t
JOIN semester_akademik s ON s.id = t.semester_id
LEFT JOIN krs k ON k.mahasiswa_id = t.mahasiswa_id AND k.semester_id = t.semester_id
-- @@

-- Ringkasan satu baris per mahasiswa untuk Home dan dashboard.
CREATE OR REPLACE VIEW v_ringkasan_mahasiswa AS
SELECT m.id AS mahasiswa_id,
       m.npm,
       m.nama,
       m.status,
       m.angkatan,
       fn_semester_ke(m.id) AS semester_ke,
       fn_ipk(m.id) AS ipk,
       (SELECT COALESCE(SUM(vt.sks), 0) FROM v_transkrip vt WHERE vt.mahasiswa_id = m.id AND vt.lulus = 1) AS sks_lulus
FROM mahasiswa m
