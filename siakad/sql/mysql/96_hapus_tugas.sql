-- Kebalikan dari 08_tugas.sql (dipakai saat: manage.py migrate dbobjects 0003).
-- Data aturan_pengingat dan kunci url_situs dibiarkan (tabelnya milik app akademik / master).
DROP EVENT IF EXISTS ev_pengingat_tugas
-- @@
DROP TRIGGER IF EXISTS trg_tugas_ai
-- @@
DROP TRIGGER IF EXISTS trg_pengumpulan_bi
-- @@
DROP TRIGGER IF EXISTS trg_pengumpulan_bu
-- @@
DROP TRIGGER IF EXISTS trg_pengumpulan_au
-- @@
DROP PROCEDURE IF EXISTS sp_rekap_nilai_tugas
-- @@
DROP PROCEDURE IF EXISTS sp_kirim_pengingat_tugas
-- @@
DROP PROCEDURE IF EXISTS sp_notifikasi_tugas
-- @@
DROP VIEW IF EXISTS v_tugas_mahasiswa
