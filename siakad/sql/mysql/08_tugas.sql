-- =====================================================================================
-- Tahap 2: Tugas, pengumpulan, dan notifikasi pengingat (proposal 3.3.3 no. 13-15)
-- Dipasang oleh apps/dbobjects/migrations/0004_objek_tugas.py. Kebalikannya: 96_hapus_tugas.sql.
--
-- Alur notifikasi (semuanya di database, aplikasi tidak perlu cron Python):
--   1. INSERT tugas            -> trg_tugas_ai -> sp_notifikasi_tugas(id, 'TUGAS_BARU')
--   2. EVENT tiap 15 menit     -> sp_kirim_pengingat_tugas -> sp_notifikasi_tugas(id, 'H-7' | 'H-3' | 'H-1' | 'J-3')
--   3. sp_notifikasi_tugas     -> notifikasi_tugas (UNIQUE: anti dobel) + notifikasi (lonceng) + antrean_email
--   4. manage.py kirim_email   -> mengirim antrean_email (Mailpit saat pengembangan)
-- Pengingat hanya untuk mahasiswa yang BELUM mengumpulkan dan akunnya sudah aktif.
--
-- Variabel sesi @siakad_seed = 1 (hanya dipakai seed_akademik): matikan notifikasi TUGAS_BARU dan
-- izinkan dikumpulkan_at di masa lalu. Aplikasi biasa tidak pernah mengisinya.
-- Waktu disimpan UTC (Django USE_TZ=True); teks untuk manusia diubah ke WIB (UTC+7, tanpa DST).
-- =====================================================================================

-- Aturan pengingat bawaan. J-3 menangkap tugas dengan tenggat singkat (dibuat < 24 jam sebelum tenggat).
INSERT IGNORE INTO aturan_pengingat (kode, label, jam_sebelum, aktif) VALUES
  ('H-7', '7 hari sebelum tenggat', 168, 1),
  ('H-3', '3 hari sebelum tenggat', 72, 1),
  ('H-1', '24 jam sebelum tenggat', 24, 1),
  ('J-3', '3 jam sebelum tenggat', 3, 1)
-- @@

INSERT IGNORE INTO pengaturan_akademik (kunci, nilai, keterangan) VALUES
  ('url_situs', 'http://127.0.0.1:8000', 'Alamat SIAKAD untuk tautan di email notifikasi')
-- @@

-- Status tugas per mahasiswa peserta. Dipakai Deadline Tracker dan tab Tugas.
--   SELESAI   = dikumpulkan sebelum tenggat      TERLAMBAT = dikumpulkan setelah tenggat
--   BELUM     = belum dikumpulkan, tenggat belum lewat
--   LEWAT     = belum dikumpulkan, tenggat sudah lewat
CREATE OR REPLACE VIEW v_tugas_mahasiswa AS
SELECT t.id AS tugas_id,
       t.kelas_id,
       pk.mahasiswa_id,
       pk.semester_id,
       mk.kode AS mk_kode,
       mk.nama AS mk_nama,
       mk.jenis AS mk_jenis,
       k.kode_kelas,
       t.judul,
       t.tenggat,
       t.terima_terlambat,
       pg.id AS pengumpulan_id,
       pg.dikumpulkan_at,
       pg.nilai,
       CASE
         WHEN pg.id IS NOT NULL AND pg.terlambat = 1 THEN 'TERLAMBAT'
         WHEN pg.id IS NOT NULL THEN 'SELESAI'
         WHEN t.tenggat > UTC_TIMESTAMP(6) THEN 'BELUM'
         ELSE 'LEWAT'
       END AS status,
       TIMESTAMPDIFF(MINUTE, UTC_TIMESTAMP(6), t.tenggat) AS sisa_menit
FROM tugas t
JOIN kelas k ON k.id = t.kelas_id
JOIN mata_kuliah mk ON mk.kode = k.mata_kuliah_id
JOIN v_peserta_kelas pk ON pk.kelas_id = t.kelas_id
LEFT JOIN pengumpulan_tugas pg ON pg.tugas_id = t.id AND pg.mahasiswa_id = pk.mahasiswa_id
-- @@

-- Membuat notifikasi satu pemicu (TUGAS_BARU atau kode aturan_pengingat) untuk satu tugas.
-- Idempoten: baris notifikasi_tugas yang sudah ada (UNIQUE tugas+mahasiswa+kode) tidak dibuat lagi,
-- sehingga event yang berjalan berulang atau terlambat tidak mengirim pengingat dobel.
CREATE PROCEDURE sp_notifikasi_tugas(IN p_tugas_id BIGINT, IN p_kode VARCHAR(12))
BEGIN
  DECLARE v_ada INT DEFAULT 1;
  DECLARE v_now DATETIME(6) DEFAULT UTC_TIMESTAMP(6);
  DECLARE v_kelas BIGINT;
  DECLARE v_judul_tugas VARCHAR(150);
  DECLARE v_mk VARCHAR(150);
  DECLARE v_tenggat_wib VARCHAR(30);
  DECLARE v_judul VARCHAR(200);
  DECLARE v_isi TEXT;
  DECLARE v_tautan VARCHAR(200);
  DECLARE v_url VARCHAR(100);
  -- Tangani NOT FOUND di sini agar tidak "bocor" ke handler kursor milik pemanggil.
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_ada = 0;

  SELECT t.kelas_id, t.judul, mk.nama, DATE_FORMAT(t.tenggat + INTERVAL 7 HOUR, '%d-%m-%Y %H:%i')
    INTO v_kelas, v_judul_tugas, v_mk, v_tenggat_wib
  FROM tugas t
  JOIN kelas k ON k.id = t.kelas_id
  JOIN mata_kuliah mk ON mk.kode = k.mata_kuliah_id
  WHERE t.id = p_tugas_id;

  IF v_ada = 1 THEN
    SET v_tautan = CONCAT('/akademik/tugas/', p_tugas_id, '/');
    SET v_url = COALESCE((SELECT nilai FROM pengaturan_akademik WHERE kunci = 'url_situs'), 'http://127.0.0.1:8000');
    IF p_kode = 'TUGAS_BARU' THEN
      SET v_judul = LEFT(CONCAT('Tugas baru: ', v_judul_tugas), 200);
      SET v_isi = CONCAT(v_mk, '. Tenggat ', v_tenggat_wib, ' WIB.');
    ELSE
      SET v_judul = LEFT(CONCAT('Pengingat ',
                                COALESCE((SELECT label FROM aturan_pengingat WHERE kode = p_kode), p_kode),
                                ': ', v_judul_tugas), 200);
      SET v_isi = CONCAT(v_mk, '. Tenggat ', v_tenggat_wib, ' WIB dan kamu belum mengumpulkan tugas ini.');
    END IF;

    -- 1) Catat pemicu untuk peserta yang belum mengumpulkan dan punya akun aktif.
    INSERT IGNORE INTO notifikasi_tugas (tugas_id, mahasiswa_id, kode_trigger, notifikasi_id, dibuat_at)
    SELECT p_tugas_id, pk.mahasiswa_id, p_kode, NULL, v_now
    FROM v_peserta_kelas pk
    JOIN akun a ON a.mahasiswa_id = pk.mahasiswa_id AND a.is_active = 1
    WHERE pk.kelas_id = v_kelas
      AND NOT EXISTS (SELECT 1 FROM pengumpulan_tugas pg
                      WHERE pg.tugas_id = p_tugas_id AND pg.mahasiswa_id = pk.mahasiswa_id)
      AND NOT EXISTS (SELECT 1 FROM notifikasi_tugas nt
                      WHERE nt.tugas_id = p_tugas_id AND nt.mahasiswa_id = pk.mahasiswa_id AND nt.kode_trigger = p_kode);

    -- 2) Notifikasi web (lonceng) untuk baris yang baru dicatat pada panggilan ini.
    INSERT INTO notifikasi (akun_id, judul, isi, tautan, tipe, dibaca_at, dibuat_at)
    SELECT a.id, v_judul, v_isi, v_tautan, 'TUGAS', NULL, v_now
    FROM notifikasi_tugas nt
    JOIN akun a ON a.mahasiswa_id = nt.mahasiswa_id
    WHERE nt.tugas_id = p_tugas_id AND nt.kode_trigger = p_kode AND nt.dibuat_at = v_now AND nt.notifikasi_id IS NULL;

    -- 3) Email lewat antrean, mengikuti preferensi (belum punya preferensi = mau email).
    INSERT INTO antrean_email (ke, subjek, isi_teks, isi_html, status, percobaan, error, dibuat_at, terkirim_at)
    SELECT a.email,
           CONCAT('[SIAKAD] ', v_judul),
           CONCAT(v_judul, CHAR(10), v_isi, CHAR(10), CHAR(10), 'Buka: ', v_url, v_tautan, CHAR(10), CHAR(10),
                  'Email otomatis SIAKAD Sains Data, mohon tidak dibalas.'),
           '', 'PENDING', 0, '', v_now, NULL
    FROM notifikasi_tugas nt
    JOIN akun a ON a.mahasiswa_id = nt.mahasiswa_id
    LEFT JOIN preferensi_notifikasi pn ON pn.akun_id = a.id
    WHERE nt.tugas_id = p_tugas_id AND nt.kode_trigger = p_kode AND nt.dibuat_at = v_now AND nt.notifikasi_id IS NULL
      AND IF(p_kode = 'TUGAS_BARU', COALESCE(pn.email_tugas, 1), COALESCE(pn.email_pengingat, 1)) = 1;

    -- 4) Tautkan pemicu ke notifikasinya (sekaligus menandai "sudah diproses").
    UPDATE notifikasi_tugas nt
    JOIN akun a ON a.mahasiswa_id = nt.mahasiswa_id
    JOIN notifikasi n ON n.akun_id = a.id AND n.dibuat_at = v_now AND n.tipe = 'TUGAS' AND n.tautan = v_tautan
                     AND n.judul = v_judul
    SET nt.notifikasi_id = n.id
    WHERE nt.tugas_id = p_tugas_id AND nt.kode_trigger = p_kode AND nt.dibuat_at = v_now AND nt.notifikasi_id IS NULL;
  END IF;
END
-- @@

-- Dipanggil event tiap 15 menit. Setiap aturan punya jendela waktu:
--   [tenggat - jam_sebelum, tenggat - jam aturan berikutnya)   (LEAD atas urutan jam menurun)
-- Jadi bila server mati beberapa hari, yang dikirim hanya pengingat yang masih relevan, bukan semuanya.
-- Syarat dibuat_at < tenggat - jam_sebelum: tugas yang dibuat 2 hari sebelum tenggat tidak
-- menerima "H-7" atau "H-3" (cukup TUGAS_BARU, lalu H-1 dan J-3).
CREATE PROCEDURE sp_kirim_pengingat_tugas()
BEGIN
  DECLARE v_selesai INT DEFAULT 0;
  DECLARE v_tugas BIGINT;
  DECLARE v_kode VARCHAR(12);
  DECLARE kursor CURSOR FOR
    SELECT t.id, a.kode
    FROM tugas t
    JOIN (
      SELECT kode, jam_sebelum, LEAD(jam_sebelum, 1, 0) OVER (ORDER BY jam_sebelum DESC) AS jam_berikut
      FROM aturan_pengingat
      WHERE aktif = 1
    ) a ON UTC_TIMESTAMP(6) >= t.tenggat - INTERVAL a.jam_sebelum HOUR
       AND UTC_TIMESTAMP(6) <  t.tenggat - INTERVAL a.jam_berikut HOUR
    WHERE t.tenggat > UTC_TIMESTAMP(6)
      AND t.dibuat_at < t.tenggat - INTERVAL a.jam_sebelum HOUR;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_selesai = 1;

  OPEN kursor;
  baca: LOOP
    FETCH kursor INTO v_tugas, v_kode;
    IF v_selesai = 1 THEN
      LEAVE baca;
    END IF;
    CALL sp_notifikasi_tugas(v_tugas, v_kode);
  END LOOP;
  CLOSE kursor;
END
-- @@

-- Butuh event_scheduler = ON (my.ini [mysqld] event_scheduler=ON). Bila OFF, event tetap terpasang
-- tetapi tidak berjalan; jalankan manual: python manage.py pengingat_tugas
CREATE EVENT ev_pengingat_tugas
ON SCHEDULE EVERY 15 MINUTE
ON COMPLETION PRESERVE
ENABLE
COMMENT 'Pengingat tugas H-7, H-3, H-1 (24 jam), J-3 ke lonceng dan antrean email'
DO CALL sp_kirim_pengingat_tugas()
-- @@

-- Notifikasi TUGAS_BARU begitu dosen membuat tugas (kecuali saat seed atau tenggat sudah lewat).
CREATE TRIGGER trg_tugas_ai
AFTER INSERT ON tugas
FOR EACH ROW
BEGIN
  IF COALESCE(@siakad_seed, 0) = 0 AND NEW.tenggat > UTC_TIMESTAMP(6) THEN
    CALL sp_notifikasi_tugas(NEW.id, 'TUGAS_BARU');
  END IF;
END
-- @@

-- Pengumpulan: hanya peserta kelas (KRS Disetujui), tolak bila lewat tenggat dan tugas tidak
-- menerima keterlambatan, waktu kumpul diisi database, kolom terlambat dihitung database.
CREATE TRIGGER trg_pengumpulan_bi
BEFORE INSERT ON pengumpulan_tugas
FOR EACH ROW
BEGIN
  DECLARE v_tenggat DATETIME(6);
  DECLARE v_terima TINYINT;
  DECLARE v_kelas BIGINT;

  SELECT kelas_id, tenggat, terima_terlambat INTO v_kelas, v_tenggat, v_terima
  FROM tugas WHERE id = NEW.tugas_id;

  IF NOT EXISTS (SELECT 1 FROM v_peserta_kelas WHERE kelas_id = v_kelas AND mahasiswa_id = NEW.mahasiswa_id) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Hanya peserta kelas (KRS disetujui) yang dapat mengumpulkan tugas';
  END IF;

  IF COALESCE(@siakad_seed, 0) = 0 OR NEW.dikumpulkan_at IS NULL THEN
    SET NEW.dikumpulkan_at = UTC_TIMESTAMP(6);
  END IF;

  IF NEW.dikumpulkan_at > v_tenggat AND v_terima = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Tenggat sudah lewat dan tugas ini tidak menerima keterlambatan';
  END IF;

  SET NEW.terlambat = (NEW.dikumpulkan_at > v_tenggat);
  SET NEW.nilai = NULL, NEW.dinilai_oleh_id = NULL, NEW.dinilai_at = NULL;
END
-- @@

-- Ganti jawaban (file berubah): aturan tenggat yang sama; tidak boleh setelah dinilai.
-- Pemberian nilai: catat waktu penilaian. Kunci (tugas, mahasiswa) tidak boleh diubah.
CREATE TRIGGER trg_pengumpulan_bu
BEFORE UPDATE ON pengumpulan_tugas
FOR EACH ROW
BEGIN
  DECLARE v_tenggat DATETIME(6);
  DECLARE v_terima TINYINT;

  IF NEW.tugas_id <> OLD.tugas_id OR NEW.mahasiswa_id <> OLD.mahasiswa_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Tugas dan mahasiswa pada pengumpulan tidak dapat diubah';
  END IF;

  IF NEW.file <> OLD.file THEN
    IF OLD.nilai IS NOT NULL THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Tugas sudah dinilai, jawaban tidak dapat diganti';
    END IF;
    SELECT tenggat, terima_terlambat INTO v_tenggat, v_terima FROM tugas WHERE id = NEW.tugas_id;
    SET NEW.dikumpulkan_at = UTC_TIMESTAMP(6);
    IF NEW.dikumpulkan_at > v_tenggat AND v_terima = 0 THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Tenggat sudah lewat dan tugas ini tidak menerima keterlambatan';
    END IF;
    SET NEW.terlambat = (NEW.dikumpulkan_at > v_tenggat);
  ELSEIF COALESCE(@siakad_seed, 0) = 0 THEN
    SET NEW.dikumpulkan_at = OLD.dikumpulkan_at, NEW.terlambat = OLD.terlambat;
  END IF;

  IF NOT (NEW.nilai <=> OLD.nilai) THEN
    SET NEW.dinilai_at = IF(NEW.nilai IS NULL, NULL, UTC_TIMESTAMP(6));
  END IF;
END
-- @@

-- BR-18: perubahan nilai tugas yang sudah pernah diberikan dicatat ke audit_log.
CREATE TRIGGER trg_pengumpulan_au
AFTER UPDATE ON pengumpulan_tugas
FOR EACH ROW
BEGIN
  IF OLD.nilai IS NOT NULL AND NOT (NEW.nilai <=> OLD.nilai) THEN
    INSERT INTO audit_log (tabel, record_id, aksi, data_lama, data_baru, oleh, waktu)
    VALUES (
      'pengumpulan_tugas', CONCAT(OLD.tugas_id, ':', OLD.mahasiswa_id), 'UPDATE',
      JSON_OBJECT('nilai', OLD.nilai, 'dinilai_oleh_id', OLD.dinilai_oleh_id),
      JSON_OBJECT('nilai', NEW.nilai, 'dinilai_oleh_id', NEW.dinilai_oleh_id),
      COALESCE(@app_user, CURRENT_USER()), UTC_TIMESTAMP(6)
    );
  END IF;
END
-- @@

-- Rekap nilai komponen TUGAS (bobot 30%) = rata-rata nilai semua tugas yang tenggatnya sudah lewat.
-- Tugas tidak dikumpulkan dihitung 0. Ditolak bila masih ada pengumpulan yang belum dinilai.
-- Upsert ke nilai_komponen memicu trg_nilai_komponen_ai/au -> sp_hitung_nilai_akhir.
CREATE PROCEDURE sp_rekap_nilai_tugas(IN p_kelas_id BIGINT, IN p_dosen_id BIGINT, OUT p_jumlah INT)
BEGIN
  DECLARE v_tugas INT DEFAULT 0;
  DECLARE v_belum_dinilai INT DEFAULT 0;
  DECLARE v_pesan VARCHAR(200);

  SELECT COUNT(*) INTO v_tugas FROM tugas WHERE kelas_id = p_kelas_id AND tenggat <= UTC_TIMESTAMP(6);
  IF v_tugas = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Belum ada tugas yang melewati tenggat untuk direkap';
  END IF;

  SELECT COUNT(*) INTO v_belum_dinilai
  FROM pengumpulan_tugas pg
  JOIN tugas t ON t.id = pg.tugas_id
  WHERE t.kelas_id = p_kelas_id AND t.tenggat <= UTC_TIMESTAMP(6) AND pg.nilai IS NULL;
  IF v_belum_dinilai > 0 THEN
    SET v_pesan = CONCAT('Masih ada ', v_belum_dinilai, ' pengumpulan yang belum dinilai');
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_pesan;
  END IF;

  INSERT INTO nilai_komponen (krs_detail_id, komponen, nilai, diinput_oleh_id, diinput_at)
  SELECT * FROM (
    SELECT pk.krs_detail_id, 'TUGAS' AS komponen,
           ROUND(SUM(COALESCE(pg.nilai, 0)) / COUNT(t.id), 2) AS rata,
           p_dosen_id AS dosen, UTC_TIMESTAMP(6) AS waktu
    FROM v_peserta_kelas pk
    JOIN tugas t ON t.kelas_id = pk.kelas_id AND t.tenggat <= UTC_TIMESTAMP(6)
    LEFT JOIN pengumpulan_tugas pg ON pg.tugas_id = t.id AND pg.mahasiswa_id = pk.mahasiswa_id
    WHERE pk.kelas_id = p_kelas_id
    GROUP BY pk.krs_detail_id
  ) AS baru
  ON DUPLICATE KEY UPDATE nilai = rata, diinput_oleh_id = dosen, diinput_at = waktu;

  SELECT COUNT(*) INTO p_jumlah FROM v_peserta_kelas WHERE kelas_id = p_kelas_id;
END
