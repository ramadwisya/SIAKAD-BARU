-- Kebalikan dari 01-05 (dipakai saat migration di-rollback: manage.py migrate dbobjects zero)
DROP TRIGGER IF EXISTS trg_pembayaran_ai
-- @@
DROP TRIGGER IF EXISTS trg_pembayaran_bi
-- @@
DROP TRIGGER IF EXISTS trg_nilai_komponen_ad
-- @@
DROP TRIGGER IF EXISTS trg_nilai_komponen_au
-- @@
DROP TRIGGER IF EXISTS trg_nilai_komponen_ai
-- @@
DROP TRIGGER IF EXISTS trg_nilai_komponen_bu
-- @@
DROP TRIGGER IF EXISTS trg_nilai_komponen_bi
-- @@
DROP TRIGGER IF EXISTS trg_nilai_au
-- @@
DROP TRIGGER IF EXISTS trg_nilai_bu
-- @@
DROP TRIGGER IF EXISTS trg_nilai_bi
-- @@
DROP PROCEDURE IF EXISTS sp_set_bobot_prodi
-- @@
DROP PROCEDURE IF EXISTS sp_hitung_nilai_akhir
-- @@
DROP VIEW IF EXISTS v_ringkasan_mahasiswa
-- @@
DROP VIEW IF EXISTS v_status_registrasi
-- @@
DROP VIEW IF EXISTS v_distribusi_huruf
-- @@
DROP VIEW IF EXISTS v_ips_semester
-- @@
DROP VIEW IF EXISTS v_transkrip
-- @@
DROP FUNCTION IF EXISTS fn_boleh_krs
-- @@
DROP FUNCTION IF EXISTS fn_ipk
-- @@
DROP FUNCTION IF EXISTS fn_semester_ke
-- @@
DROP FUNCTION IF EXISTS fn_max_sks
-- @@
DROP FUNCTION IF EXISTS fn_pengaturan_int
-- @@
ALTER TABLE akun DROP CHECK ck_akun_satu_identitas
-- @@
ALTER TABLE semester_akademik DROP INDEX uq_semester_satu_aktif, DROP COLUMN aktif_kunci
