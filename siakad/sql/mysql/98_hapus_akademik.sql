-- Kebalikan dari 06_akademik.sql (dipakai saat: manage.py migrate dbobjects 0001)
DROP TRIGGER IF EXISTS trg_presensi_au
-- @@
DROP TRIGGER IF EXISTS trg_presensi_bu
-- @@
DROP TRIGGER IF EXISTS trg_presensi_bi
-- @@
DROP VIEW IF EXISTS v_rekap_presensi
-- @@
DROP FUNCTION IF EXISTS fn_layak_ujian
-- @@
DROP FUNCTION IF EXISTS fn_persen_hadir
-- @@
DROP VIEW IF EXISTS v_peserta_kelas
