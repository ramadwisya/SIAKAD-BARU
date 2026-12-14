-- Kebalikan dari 09_krs.sql (dipakai saat: manage.py migrate dbobjects 0004).
DROP TRIGGER IF EXISTS trg_krs_au
-- @@
DROP TRIGGER IF EXISTS trg_krs_bu
-- @@
DROP PROCEDURE IF EXISTS sp_putuskan_krs
-- @@
DROP PROCEDURE IF EXISTS sp_ajukan_krs
-- @@
DROP VIEW IF EXISTS v_mk_bermasalah
-- @@
DROP VIEW IF EXISTS v_khs_semester
-- @@
DROP VIEW IF EXISTS v_khs
-- @@
DROP VIEW IF EXISTS v_kuota_kelas
-- @@
DROP FUNCTION IF EXISTS fn_prasyarat_terpenuhi
-- @@
DROP FUNCTION IF EXISTS fn_prasyarat_lulus
