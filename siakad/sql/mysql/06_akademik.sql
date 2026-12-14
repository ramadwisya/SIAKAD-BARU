-- =====================================================================
-- 06_akademik.sql - objek SQL modul Akademik (LMS) tahap 1: peserta kelas dan presensi
-- Dipasang oleh apps/dbobjects/migrations/0002_objek_akademik.py SETELAH tabel akademik dibuat.
-- Pemisah statement: baris "-- @@" (lihat apps/dbobjects/sql_loader.py).
-- =====================================================================

-- BR-08: peserta kelas = mahasiswa dengan KRS DISETUJUI yang memuat kelas tersebut.
-- Satu sumber untuk daftar peserta, hak akses materi, dan presensi.
CREATE OR REPLACE VIEW v_peserta_kelas AS
SELECT kd.kelas_id,
       k.mahasiswa_id,
       k.semester_id,
       kd.id AS krs_detail_id,
       m.npm,
       m.nama
FROM krs k
JOIN krs_detail kd ON kd.krs_id = k.id
JOIN mahasiswa m ON m.id = k.mahasiswa_id
WHERE k.status = 'DISETUJUI'
-- @@

-- BR-12: persentase kehadiran dari pertemuan yang SUDAH berlangsung (status SELESAI).
-- Hadir, Izin, dan Sakit dihitung hadir. Pertemuan selesai tanpa catatan presensi dihitung Alpa.
-- Belum ada pertemuan selesai -> 100 (belum ada yang bisa mengurangi kehadiran).
CREATE FUNCTION fn_persen_hadir(p_mahasiswa_id BIGINT, p_kelas_id BIGINT)
RETURNS DECIMAL(5,1)
READS SQL DATA
BEGIN
  DECLARE v_selesai INT DEFAULT 0;
  DECLARE v_hadir INT DEFAULT 0;

  SELECT COUNT(*) INTO v_selesai
  FROM pertemuan
  WHERE kelas_id = p_kelas_id AND status = 'SELESAI';

  IF v_selesai = 0 THEN
    RETURN 100.0;
  END IF;

  SELECT COUNT(*) INTO v_hadir
  FROM presensi pr
  JOIN pertemuan pt ON pt.id = pr.pertemuan_id
  WHERE pt.kelas_id = p_kelas_id
    AND pt.status = 'SELESAI'
    AND pr.mahasiswa_id = p_mahasiswa_id
    AND pr.status IN ('H', 'I', 'S');

  RETURN ROUND(100 * v_hadir / v_selesai, 1);
END
-- @@

-- BR-12: layak mendaftar ETS/EAS jika kehadiran >= min_hadir_ujian_persen (default 80).
-- Dipakai nanti oleh sp_daftar_ujian (modul Ujian).
CREATE FUNCTION fn_layak_ujian(p_mahasiswa_id BIGINT, p_kelas_id BIGINT)
RETURNS TINYINT
READS SQL DATA
BEGIN
  RETURN IF(fn_persen_hadir(p_mahasiswa_id, p_kelas_id) >= COALESCE(fn_pengaturan_int('min_hadir_ujian_persen'), 80), 1, 0);
END
-- @@

-- Rekap presensi per peserta per kelas. Dipakai tab Peserta (dosen), tab Presensi (mahasiswa),
-- kartu kelas di beranda Akademik, dan menu Administrasi > Presensi.
-- Rumus persen sama dengan fn_persen_hadir; konsistensinya diuji dengan query di README bagian 8.
CREATE OR REPLACE VIEW v_rekap_presensi AS
SELECT r.kelas_id,
       r.mahasiswa_id,
       r.semester_id,
       r.pertemuan_selesai,
       r.hadir,
       r.izin,
       r.sakit,
       r.pertemuan_selesai - (r.hadir + r.izin + r.sakit) AS alpa,
       IF(r.pertemuan_selesai = 0, 100.0,
          ROUND(100 * (r.hadir + r.izin + r.sakit) / r.pertemuan_selesai, 1)) AS persen_hadir,
       IF(IF(r.pertemuan_selesai = 0, 100.0,
             ROUND(100 * (r.hadir + r.izin + r.sakit) / r.pertemuan_selesai, 1))
          >= COALESCE(fn_pengaturan_int('min_hadir_ujian_persen'), 80), 1, 0) AS layak_ujian
FROM (
  SELECT pk.kelas_id,
         pk.mahasiswa_id,
         pk.semester_id,
         COUNT(pt.id) AS pertemuan_selesai,
         CAST(COALESCE(SUM(pr.status = 'H'), 0) AS SIGNED) AS hadir,
         CAST(COALESCE(SUM(pr.status = 'I'), 0) AS SIGNED) AS izin,
         CAST(COALESCE(SUM(pr.status = 'S'), 0) AS SIGNED) AS sakit
  FROM v_peserta_kelas pk
  LEFT JOIN pertemuan pt ON pt.kelas_id = pk.kelas_id AND pt.status = 'SELESAI'
  LEFT JOIN presensi pr ON pr.pertemuan_id = pt.id AND pr.mahasiswa_id = pk.mahasiswa_id
  GROUP BY pk.kelas_id, pk.mahasiswa_id, pk.semester_id
) r
-- @@

-- BR-08 + BR-11: presensi hanya boleh dicatat untuk peserta kelas (KRS Disetujui).
CREATE TRIGGER trg_presensi_bi
BEFORE INSERT ON presensi
FOR EACH ROW
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pertemuan pt
    JOIN krs_detail kd ON kd.kelas_id = pt.kelas_id
    JOIN krs k ON k.id = kd.krs_id
    WHERE pt.id = NEW.pertemuan_id
      AND k.mahasiswa_id = NEW.mahasiswa_id
      AND k.status = 'DISETUJUI'
  ) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Mahasiswa bukan peserta kelas ini (KRS belum disetujui)';
  END IF;
END
-- @@

-- Baris presensi tidak boleh dipindah ke pertemuan atau mahasiswa lain; yang boleh diubah hanya status.
CREATE TRIGGER trg_presensi_bu
BEFORE UPDATE ON presensi
FOR EACH ROW
BEGIN
  IF NEW.pertemuan_id <> OLD.pertemuan_id OR NEW.mahasiswa_id <> OLD.mahasiswa_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Pertemuan dan mahasiswa pada presensi tidak bisa diubah';
  END IF;
END
-- @@

-- BR-18: setiap PERUBAHAN status presensi dicatat ke audit_log, lengkap dengan NIP pengubah (@app_user).
-- Pencatatan pertama (INSERT) tidak diaudit karena sudah tercatat di baris presensi itu sendiri.
CREATE TRIGGER trg_presensi_au
AFTER UPDATE ON presensi
FOR EACH ROW
BEGIN
  IF NEW.status <> OLD.status THEN
    INSERT INTO audit_log (tabel, record_id, aksi, data_lama, data_baru, oleh, waktu)
    VALUES (
      'presensi', CONCAT(OLD.pertemuan_id, ':', OLD.mahasiswa_id), 'UPDATE',
      JSON_OBJECT('status', OLD.status, 'dicatat_oleh_id', OLD.dicatat_oleh_id),
      JSON_OBJECT('status', NEW.status, 'dicatat_oleh_id', NEW.dicatat_oleh_id),
      COALESCE(@app_user, CURRENT_USER()), UTC_TIMESTAMP(6)
    );
  END IF;
END
