-- =====================================================================
-- 01_tabel.sql - constraint tambahan yang tidak bisa diekspresikan lewat model Django
-- Dijalankan otomatis oleh migration apps/dbobjects. Pemisah antar-statement: baris "-- @@"
-- =====================================================================

-- Hanya SATU semester boleh aktif.
-- MySQL tidak punya partial unique index (PostgreSQL: UNIQUE ... WHERE is_aktif).
-- Padanannya: generated column yang bernilai 1 untuk semester aktif dan NULL untuk lainnya,
-- lalu diberi UNIQUE. NULL boleh berulang, angka 1 hanya boleh muncul sekali.
ALTER TABLE semester_akademik
  ADD COLUMN aktif_kunci TINYINT AS (IF(is_aktif = 1, 1, NULL)) STORED,
  ADD UNIQUE KEY uq_semester_satu_aktif (aktif_kunci)
-- @@

-- Satu akun hanya boleh terhubung ke paling banyak satu identitas (mahasiswa / dosen).
-- Akun tanpa identitas = Superadmin. Di MySQL ekspresi boolean bernilai 0/1, jadi bisa dijumlahkan.
ALTER TABLE akun
  ADD CONSTRAINT ck_akun_satu_identitas
  CHECK ((mahasiswa_id IS NOT NULL) + (dosen_id IS NOT NULL) <= 1)
