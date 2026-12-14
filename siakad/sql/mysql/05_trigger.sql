-- =====================================================================
-- 05_trigger.sql - trigger
-- MySQL: satu trigger hanya untuk satu event (INSERT/UPDATE/DELETE) dan selalu FOR EACH ROW.
-- Penamaan: trg_<tabel>_<b|a><i|u|d>  (b=before, a=after; i=insert, u=update, d=delete)
-- Waktu ditulis dengan UTC_TIMESTAMP() karena Django menyimpan datetime dalam UTC (USE_TZ=True).
-- =====================================================================

-- ---------- nilai: konversi angka -> huruf mutu (BR-15) ----------
CREATE TRIGGER trg_nilai_bi
BEFORE INSERT ON nilai
FOR EACH ROW
BEGIN
  DECLARE v_huruf VARCHAR(2) DEFAULT NULL;
  DECLARE v_bobot DECIMAL(3,2) DEFAULT NULL;
  IF NEW.nilai_angka IS NOT NULL THEN
    SELECT huruf, bobot INTO v_huruf, v_bobot
    FROM skala_nilai
    WHERE batas_bawah <= NEW.nilai_angka
    ORDER BY batas_bawah DESC
    LIMIT 1;
  END IF;
  SET NEW.huruf = v_huruf, NEW.bobot = v_bobot;
END
-- @@

-- ---------- nilai: kunci + konversi saat update (BR-15, BR-18) ----------
CREATE TRIGGER trg_nilai_bu
BEFORE UPDATE ON nilai
FOR EACH ROW
BEGIN
  DECLARE v_huruf VARCHAR(2) DEFAULT NULL;
  DECLARE v_bobot DECIMAL(3,2) DEFAULT NULL;

  IF OLD.dikunci = 1 AND NEW.dikunci = 1 AND NOT (NEW.nilai_angka <=> OLD.nilai_angka) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Nilai sudah dikunci dan tidak bisa diubah';
  END IF;

  IF NEW.nilai_angka IS NOT NULL THEN
    SELECT huruf, bobot INTO v_huruf, v_bobot
    FROM skala_nilai
    WHERE batas_bawah <= NEW.nilai_angka
    ORDER BY batas_bawah DESC
    LIMIT 1;
  END IF;
  SET NEW.huruf = v_huruf, NEW.bobot = v_bobot;
END
-- @@

-- ---------- nilai: audit perubahan angka yang SUDAH pernah terisi, dan perubahan status kunci (BR-18) ----------
-- Pengisian pertama (NULL -> angka) tidak dicatat agar audit log tidak penuh noise.
-- @app_user diisi middleware Django (apps/core/middleware.py) dengan NPM/NIP pengguna.
CREATE TRIGGER trg_nilai_au
AFTER UPDATE ON nilai
FOR EACH ROW
BEGIN
  IF (OLD.nilai_angka IS NOT NULL AND NOT (NEW.nilai_angka <=> OLD.nilai_angka))
     OR NEW.dikunci <> OLD.dikunci THEN
    INSERT INTO audit_log (tabel, record_id, aksi, data_lama, data_baru, oleh, waktu)
    VALUES (
      'nilai', OLD.krs_detail_id, IF(NEW.dikunci <> OLD.dikunci, 'KUNCI', 'UPDATE'),
      JSON_OBJECT('nilai_angka', OLD.nilai_angka, 'huruf', OLD.huruf, 'dikunci', OLD.dikunci),
      JSON_OBJECT('nilai_angka', NEW.nilai_angka, 'huruf', NEW.huruf, 'dikunci', NEW.dikunci),
      COALESCE(@app_user, CURRENT_USER()), UTC_TIMESTAMP(6)
    );
  END IF;
END
-- @@

-- ---------- nilai_komponen: tolak perubahan bila nilai sudah dikunci (BR-18) ----------
CREATE TRIGGER trg_nilai_komponen_bi
BEFORE INSERT ON nilai_komponen
FOR EACH ROW
BEGIN
  IF EXISTS (SELECT 1 FROM nilai WHERE krs_detail_id = NEW.krs_detail_id AND dikunci = 1) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Nilai mata kuliah ini sudah dikunci';
  END IF;
END
-- @@

CREATE TRIGGER trg_nilai_komponen_bu
BEFORE UPDATE ON nilai_komponen
FOR EACH ROW
BEGIN
  IF EXISTS (SELECT 1 FROM nilai WHERE krs_detail_id = NEW.krs_detail_id AND dikunci = 1) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Nilai mata kuliah ini sudah dikunci';
  END IF;
END
-- @@

-- ---------- nilai_komponen: hitung ulang nilai akhir setiap kali komponen berubah (BR-15) ----------
CREATE TRIGGER trg_nilai_komponen_ai
AFTER INSERT ON nilai_komponen
FOR EACH ROW
BEGIN
  CALL sp_hitung_nilai_akhir(NEW.krs_detail_id);
END
-- @@

CREATE TRIGGER trg_nilai_komponen_au
AFTER UPDATE ON nilai_komponen
FOR EACH ROW
BEGIN
  CALL sp_hitung_nilai_akhir(NEW.krs_detail_id);
END
-- @@

CREATE TRIGGER trg_nilai_komponen_ad
AFTER DELETE ON nilai_komponen
FOR EACH ROW
BEGIN
  CALL sp_hitung_nilai_akhir(OLD.krs_detail_id);
END
-- @@

-- ---------- pembayaran: validasi sebelum masuk ----------
-- Tagihan yang sudah lunas tidak menerima pembayaran lagi (mencegah pembayaran ganda).
CREATE TRIGGER trg_pembayaran_bi
BEFORE INSERT ON pembayaran
FOR EACH ROW
BEGIN
  IF (SELECT status FROM tagihan_ukt WHERE id = NEW.tagihan_id) = 'LUNAS' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Tagihan UKT ini sudah lunas';
  END IF;
END
-- @@

-- ---------- pembayaran: pelunasan otomatis (BR-20) ----------
-- Tagihan lunas bila total pembayaran >= nominal tagihan (UKT dibayar penuh, tanpa cicilan).
CREATE TRIGGER trg_pembayaran_ai
AFTER INSERT ON pembayaran
FOR EACH ROW
BEGIN
  DECLARE v_total DECIMAL(14,0) DEFAULT 0;
  DECLARE v_nominal DECIMAL(12,0) DEFAULT 0;

  SELECT COALESCE(SUM(jumlah), 0) INTO v_total FROM pembayaran WHERE tagihan_id = NEW.tagihan_id;
  SELECT nominal INTO v_nominal FROM tagihan_ukt WHERE id = NEW.tagihan_id;
  IF v_total >= v_nominal THEN
    UPDATE tagihan_ukt SET status = 'LUNAS', lunas_at = UTC_TIMESTAMP(6)
    WHERE id = NEW.tagihan_id AND status <> 'LUNAS';
  END IF;
END
