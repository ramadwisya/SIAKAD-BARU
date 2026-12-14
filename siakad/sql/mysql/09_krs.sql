-- =====================================================================================
-- Tahap 3-5: KRS (isi, validasi dosen wali), KHS & transkrip, UKT di perwalian.
-- Dipasang oleh apps/dbobjects/migrations/0005_objek_krs.py. Kebalikannya: 95_hapus_krs.sql.
--
-- Alur KRS:
--   mahasiswa memilih kelas -> Python menyimpan krs (DRAFT/REVISI) + krs_detail dalam satu transaksi
--   -> CALL sp_ajukan_krs: SEMUA aturan dicek ulang di database (periode, status, UKT, SKS, kelas ganda,
--      bentrok jadwal, prasyarat, kuota dengan kunci baris) -> status DIAJUKAN + notifikasi dosen wali.
--   -> dosen wali: CALL sp_putuskan_krs -> DISETUJUI / REVISI (+catatan) + notifikasi mahasiswa.
--   Bila satu aturan gagal, SIGNAL membatalkan seluruh transaksi (pilihan kelas tidak tersimpan setengah).
-- Procedure tanpa START TRANSACTION (lihat 04_prosedur.sql): transaksi milik aplikasi.
-- =====================================================================================

-- Prasyarat satu mata kuliah lulus dengan huruf minimal tertentu (nilai terbaik, sudah dikunci).
CREATE FUNCTION fn_prasyarat_lulus(p_mahasiswa_id BIGINT, p_mk_kode VARCHAR(10), p_huruf_min VARCHAR(2))
RETURNS TINYINT
READS SQL DATA
BEGIN
  RETURN EXISTS (
    SELECT 1
    FROM v_transkrip t
    JOIN skala_nilai s ON s.huruf = p_huruf_min
    WHERE t.mahasiswa_id = p_mahasiswa_id AND t.mk_kode = p_mk_kode AND t.bobot >= s.bobot
  );
END
-- @@

-- Semua prasyarat sebuah mata kuliah terpenuhi (1) atau belum (0). Dipakai halaman KRS dan sp_ajukan_krs.
CREATE FUNCTION fn_prasyarat_terpenuhi(p_mahasiswa_id BIGINT, p_mk_kode VARCHAR(10))
RETURNS TINYINT
READS SQL DATA
BEGIN
  RETURN NOT EXISTS (
    SELECT 1
    FROM prasyarat_mk p
    WHERE p.mata_kuliah_id = p_mk_kode
      AND fn_prasyarat_lulus(p_mahasiswa_id, p.prasyarat_id, p.nilai_minimal) = 0
  );
END
-- @@

-- Kursi terpakai per kelas: KRS yang DIAJUKAN atau DISETUJUI (REVISI dan DRAFT tidak memegang kursi).
CREATE OR REPLACE VIEW v_kuota_kelas AS
SELECT kl.id AS kelas_id,
       kl.semester_id,
       kl.kuota,
       COUNT(k.id) AS terisi,
       kl.kuota - COUNT(k.id) AS sisa
FROM kelas kl
LEFT JOIN krs_detail kd ON kd.kelas_id = kl.id
LEFT JOIN krs k ON k.id = kd.krs_id AND k.status IN ('DIAJUKAN', 'DISETUJUI')
GROUP BY kl.id, kl.semester_id, kl.kuota
-- @@

-- KHS: satu baris per mata kuliah pada KRS yang disetujui. Nilai kosong = semester berjalan / belum dikunci.
CREATE OR REPLACE VIEW v_khs AS
SELECT k.mahasiswa_id,
       k.semester_id,
       s.kode AS semester_kode,
       s.tahun_ajaran,
       s.jenis AS jenis_semester,
       mk.kode AS mk_kode,
       mk.nama AS mk_nama,
       mk.jenis AS jenis_mk,
       mk.sks,
       kl.kode_kelas,
       IF(n.dikunci = 1, n.nilai_angka, NULL) AS nilai_angka,
       IF(n.dikunci = 1, n.huruf, NULL) AS huruf,
       IF(n.dikunci = 1, n.bobot, NULL) AS bobot,
       IF(n.dikunci = 1, ROUND(n.bobot * mk.sks, 2), NULL) AS mutu,
       IF(n.dikunci = 1, sn.lulus, NULL) AS lulus
FROM krs k
JOIN semester_akademik s ON s.id = k.semester_id
JOIN krs_detail kd ON kd.krs_id = k.id
JOIN kelas kl ON kl.id = kd.kelas_id
JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
LEFT JOIN nilai n ON n.krs_detail_id = kd.id
LEFT JOIN skala_nilai sn ON sn.huruf = n.huruf
WHERE k.status = 'DISETUJUI'
-- @@

-- Ringkasan KHS per semester + label tren (proposal: Naik / Stabil / Turun dibanding semester sebelumnya).
-- Ambang 0,10 poin IPS: perubahan kecil dianggap Stabil agar label tidak berganti-ganti karena satu nilai.
CREATE OR REPLACE VIEW v_khs_semester AS
SELECT t.*,
       CASE
         WHEN t.perubahan IS NULL THEN 'AWAL'
         WHEN t.perubahan >= 0.10 THEN 'NAIK'
         WHEN t.perubahan <= -0.10 THEN 'TURUN'
         ELSE 'STABIL'
       END AS label_tren
FROM v_tren_ips t
-- @@

-- Mata kuliah bermasalah: nilai TERBAIK masih D atau E (perlu diulang / diperbaiki). Untuk perwalian.
CREATE OR REPLACE VIEW v_mk_bermasalah AS
SELECT t.mahasiswa_id, t.mk_kode, t.mk_nama, t.sks, t.huruf, t.lulus, t.semester_kode
FROM v_transkrip t
WHERE t.huruf IN ('D', 'E')
-- @@

CREATE PROCEDURE sp_ajukan_krs(IN p_krs_id BIGINT)
BEGIN
  DECLARE v_mhs BIGINT DEFAULT NULL;
  DECLARE v_sem BIGINT;
  DECLARE v_status VARCHAR(9);
  DECLARE v_mulai DATETIME(6);
  DECLARE v_selesai DATETIME(6);
  DECLARE v_status_mhs VARCHAR(8);
  DECLARE v_nama VARCHAR(100);
  DECLARE v_jumlah INT DEFAULT 0;
  DECLARE v_sks INT DEFAULT 0;
  DECLARE v_max INT DEFAULT 20;
  DECLARE v_kunci INT DEFAULT 0;
  DECLARE v_pesan VARCHAR(128) DEFAULT NULL;

  SELECT k.mahasiswa_id, k.semester_id, k.status, s.krs_mulai, s.krs_selesai, m.status, m.nama
    INTO v_mhs, v_sem, v_status, v_mulai, v_selesai, v_status_mhs, v_nama
  FROM krs k
  JOIN semester_akademik s ON s.id = k.semester_id
  JOIN mahasiswa m ON m.id = k.mahasiswa_id
  WHERE k.id = p_krs_id
  FOR UPDATE;

  IF v_mhs IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'KRS tidak ditemukan';
  END IF;
  IF v_status NOT IN ('DRAFT', 'REVISI') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'KRS ini sudah diajukan atau disetujui';
  END IF;
  IF v_mulai IS NULL OR v_selesai IS NULL OR UTC_TIMESTAMP(6) < v_mulai OR UTC_TIMESTAMP(6) > v_selesai THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Periode pengisian KRS semester ini sedang ditutup';
  END IF;
  IF v_status_mhs <> 'AKTIF' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Hanya mahasiswa berstatus Aktif yang dapat mengisi KRS';
  END IF;
  -- BR-03
  IF fn_boleh_krs(v_mhs, v_sem) = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'UKT semester ini belum lunas';
  END IF;

  -- Kunci baris kelas yang dipilih: dua pengajuan bersamaan untuk kursi terakhir diproses bergiliran.
  SELECT COUNT(*) INTO v_kunci
  FROM kelas
  WHERE id IN (SELECT kelas_id FROM krs_detail WHERE krs_id = p_krs_id)
  FOR UPDATE;

  SELECT COUNT(*), COALESCE(SUM(mk.sks), 0) INTO v_jumlah, v_sks
  FROM krs_detail kd
  JOIN kelas kl ON kl.id = kd.kelas_id
  JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
  WHERE kd.krs_id = p_krs_id;
  IF v_jumlah = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Pilih minimal satu kelas';
  END IF;

  IF EXISTS (SELECT 1 FROM krs_detail kd JOIN kelas kl ON kl.id = kd.kelas_id
             WHERE kd.krs_id = p_krs_id AND kl.semester_id <> v_sem) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ada kelas yang bukan dari semester KRS ini';
  END IF;

  -- BR-04
  SET v_max = COALESCE(fn_max_sks(), 20);
  IF v_sks > v_max THEN
    SET v_pesan = CONCAT('Total ', v_sks, ' SKS melebihi batas ', v_max, ' SKS');
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_pesan;
  END IF;

  SET v_pesan = NULL;
  SELECT LEFT(CONCAT('Mata kuliah dipilih lebih dari satu kelas: ', mk.nama), 128) INTO v_pesan
  FROM krs_detail kd
  JOIN kelas kl ON kl.id = kd.kelas_id
  JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
  WHERE kd.krs_id = p_krs_id
  GROUP BY mk.kode, mk.nama
  HAVING COUNT(*) > 1
  LIMIT 1;
  IF v_pesan IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_pesan;
  END IF;

  -- Bentrok: hari sama dan rentang jam beririsan (mulai1 < selesai2 dan mulai2 < selesai1).
  SET v_pesan = NULL;
  SELECT LEFT(CONCAT('Jadwal bentrok: ', m1.nama, ' dan ', m2.nama), 128) INTO v_pesan
  FROM krs_detail d1
  JOIN kelas k1 ON k1.id = d1.kelas_id
  JOIN mata_kuliah m1 ON m1.kode = k1.mata_kuliah_id
  JOIN krs_detail d2 ON d2.krs_id = d1.krs_id AND d2.kelas_id > d1.kelas_id
  JOIN kelas k2 ON k2.id = d2.kelas_id
  JOIN mata_kuliah m2 ON m2.kode = k2.mata_kuliah_id
  WHERE d1.krs_id = p_krs_id
    AND k1.hari = k2.hari AND k1.jam_mulai < k2.jam_selesai AND k2.jam_mulai < k1.jam_selesai
  LIMIT 1;
  IF v_pesan IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_pesan;
  END IF;

  SET v_pesan = NULL;
  SELECT LEFT(CONCAT('Prasyarat belum lulus: ', mk.nama, ' butuh ', pr.nama, ' minimal ', p.nilai_minimal), 128)
    INTO v_pesan
  FROM krs_detail kd
  JOIN kelas kl ON kl.id = kd.kelas_id
  JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
  JOIN prasyarat_mk p ON p.mata_kuliah_id = mk.kode
  JOIN mata_kuliah pr ON pr.kode = p.prasyarat_id
  WHERE kd.krs_id = p_krs_id
    AND fn_prasyarat_lulus(v_mhs, p.prasyarat_id, p.nilai_minimal) = 0
  LIMIT 1;
  IF v_pesan IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_pesan;
  END IF;

  SET v_pesan = NULL;
  SELECT LEFT(CONCAT('Kuota penuh: ', mk.nama, ' kelas ', kl.kode_kelas), 128) INTO v_pesan
  FROM krs_detail kd
  JOIN kelas kl ON kl.id = kd.kelas_id
  JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
  WHERE kd.krs_id = p_krs_id
    AND (SELECT COUNT(*)
         FROM krs_detail x
         JOIN krs k ON k.id = x.krs_id
         WHERE x.kelas_id = kl.id AND k.id <> p_krs_id AND k.status IN ('DIAJUKAN', 'DISETUJUI')) >= kl.kuota
  LIMIT 1;
  IF v_pesan IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_pesan;
  END IF;

  UPDATE krs
  SET status = 'DIAJUKAN', total_sks = v_sks, diajukan_at = UTC_TIMESTAMP(6),
      diputuskan_at = NULL, diputuskan_oleh_id = NULL
  WHERE id = p_krs_id;

  -- Lonceng dosen wali.
  INSERT INTO notifikasi (akun_id, judul, isi, tautan, tipe, dibaca_at, dibuat_at)
  SELECT a.id,
         LEFT(CONCAT('KRS diajukan: ', v_nama), 200),
         CONCAT(v_sks, ' SKS menunggu persetujuan Anda.'),
         CONCAT('/administrasi/perwalian/krs/', p_krs_id, '/'),
         'KRS', NULL, UTC_TIMESTAMP(6)
  FROM mahasiswa m
  JOIN akun a ON a.dosen_id = m.dosen_wali_id
  WHERE m.id = v_mhs;
END
-- @@

CREATE PROCEDURE sp_putuskan_krs(IN p_krs_id BIGINT, IN p_dosen_id BIGINT, IN p_keputusan VARCHAR(9),
                                 IN p_catatan TEXT)
BEGIN
  DECLARE v_mhs BIGINT DEFAULT NULL;
  DECLARE v_status VARCHAR(9);
  DECLARE v_wali BIGINT;
  DECLARE v_label VARCHAR(30);

  SELECT k.mahasiswa_id, k.status, m.dosen_wali_id, CONCAT(s.tahun_ajaran, ' ', IF(s.jenis = 'GANJIL', 'Ganjil', 'Genap'))
    INTO v_mhs, v_status, v_wali, v_label
  FROM krs k
  JOIN mahasiswa m ON m.id = k.mahasiswa_id
  JOIN semester_akademik s ON s.id = k.semester_id
  WHERE k.id = p_krs_id
  FOR UPDATE;

  IF v_mhs IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'KRS tidak ditemukan';
  END IF;
  IF v_wali <> p_dosen_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Hanya dosen wali mahasiswa ini yang dapat memutuskan KRS';
  END IF;
  IF v_status <> 'DIAJUKAN' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'KRS ini tidak sedang menunggu persetujuan';
  END IF;
  IF p_keputusan NOT IN ('DISETUJUI', 'REVISI') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Keputusan harus DISETUJUI atau REVISI';
  END IF;
  IF p_keputusan = 'REVISI' AND TRIM(COALESCE(p_catatan, '')) = '' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Catatan wajib diisi saat meminta revisi';
  END IF;

  UPDATE krs
  SET status = p_keputusan, diputuskan_at = UTC_TIMESTAMP(6), diputuskan_oleh_id = p_dosen_id,
      catatan = TRIM(COALESCE(p_catatan, ''))
  WHERE id = p_krs_id;

  INSERT INTO notifikasi (akun_id, judul, isi, tautan, tipe, dibaca_at, dibuat_at)
  SELECT a.id,
         IF(p_keputusan = 'DISETUJUI', CONCAT('KRS ', v_label, ' disetujui'), CONCAT('KRS ', v_label, ' perlu revisi')),
         IF(p_keputusan = 'DISETUJUI', 'Dosen wali menyetujui KRS kamu. KRS sudah bisa dicetak.',
            CONCAT('Catatan dosen wali: ', TRIM(p_catatan))),
         '/administrasi/krs/', 'KRS', NULL, UTC_TIMESTAMP(6)
  FROM akun a
  WHERE a.mahasiswa_id = v_mhs;
END
-- @@

-- Status KRS hanya boleh berpindah sesuai alur. Jalur lain (mis. edit manual di panel admin) ditolak.
-- @siakad_seed = 1 (seed data) dikecualikan.
CREATE TRIGGER trg_krs_bu
BEFORE UPDATE ON krs
FOR EACH ROW
BEGIN
  DECLARE v_pesan VARCHAR(128);
  IF NEW.status <> OLD.status AND COALESCE(@siakad_seed, 0) = 0
     AND NOT ((OLD.status IN ('DRAFT', 'REVISI') AND NEW.status = 'DIAJUKAN')
              OR (OLD.status = 'DIAJUKAN' AND NEW.status IN ('DISETUJUI', 'REVISI', 'DRAFT'))) THEN
    SET v_pesan = CONCAT('Perubahan status KRS tidak valid: ', OLD.status, ' ke ', NEW.status);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_pesan;
  END IF;
  IF NEW.mahasiswa_id <> OLD.mahasiswa_id OR NEW.semester_id <> OLD.semester_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Mahasiswa dan semester pada KRS tidak dapat diubah';
  END IF;
END
-- @@

-- Setiap perpindahan status KRS dicatat ke audit_log (siapa, kapan, dari mana ke mana, catatan wali).
CREATE TRIGGER trg_krs_au
AFTER UPDATE ON krs
FOR EACH ROW
BEGIN
  IF NEW.status <> OLD.status THEN
    INSERT INTO audit_log (tabel, record_id, aksi, data_lama, data_baru, oleh, waktu)
    VALUES (
      'krs', OLD.id, 'STATUS',
      JSON_OBJECT('status', OLD.status, 'total_sks', OLD.total_sks),
      JSON_OBJECT('status', NEW.status, 'total_sks', NEW.total_sks, 'catatan', NEW.catatan,
                  'diputuskan_oleh_id', NEW.diputuskan_oleh_id),
      COALESCE(@app_user, CURRENT_USER()), UTC_TIMESTAMP(6)
    );
  END IF;
END
