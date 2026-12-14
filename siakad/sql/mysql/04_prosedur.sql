-- =====================================================================
-- 04_prosedur.sql - stored procedure
-- Procedure di sini SENGAJA tidak memakai START TRANSACTION: di MySQL perintah itu
-- melakukan COMMIT implisit pada transaksi pemanggil (transaction.atomic di Django).
-- Transaksi dikendalikan oleh aplikasi; procedure cukup memvalidasi lebih dulu baru menulis.
-- =====================================================================

-- BR-15: hitung ulang nilai akhir satu mata kuliah dari 3 komponen dan bobot prodi
-- (Tugas 30%, ETS 35%, EAS 35%). Nilai akhir baru terisi bila ketiga komponen sudah ada.
CREATE PROCEDURE sp_hitung_nilai_akhir(IN p_krs_detail_id BIGINT)
BEGIN
  DECLARE v_prodi BIGINT DEFAULT NULL;
  DECLARE v_total DECIMAL(9,4) DEFAULT NULL;
  DECLARE v_jumlah INT DEFAULT 0;

  SELECT m.prodi_id INTO v_prodi
  FROM krs_detail kd
  JOIN krs k ON k.id = kd.krs_id
  JOIN mahasiswa m ON m.id = k.mahasiswa_id
  WHERE kd.id = p_krs_detail_id;

  SELECT SUM(bk.bobot * nk.nilai) / 100, COUNT(*) INTO v_total, v_jumlah
  FROM nilai_komponen nk
  JOIN bobot_komponen bk ON bk.komponen = nk.komponen AND bk.prodi_id = v_prodi
  WHERE nk.krs_detail_id = p_krs_detail_id;

  -- Upsert. Trigger trg_nilai_bi / trg_nilai_bu mengisi huruf mutu dan bobot.
  INSERT INTO nilai (krs_detail_id, nilai_angka, dikunci, diperbarui_at)
  VALUES (p_krs_detail_id, IF(v_jumlah = 3, ROUND(v_total, 2), NULL), 0, UTC_TIMESTAMP(6)) AS baru
  ON DUPLICATE KEY UPDATE nilai_angka = baru.nilai_angka, diperbarui_at = baru.diperbarui_at;
END
-- @@

-- BR-14: bobot komponen seragam satu prodi, total WAJIB 100.
-- PostgreSQL bisa memakai DEFERRABLE constraint trigger; MySQL tidak punya, jadi validasi
-- dilakukan di procedure SEBELUM menulis, sehingga tidak pernah ada keadaan total != 100.
CREATE PROCEDURE sp_set_bobot_prodi(
  IN p_prodi_id BIGINT,
  IN p_tugas DECIMAL(5,2),
  IN p_ets DECIMAL(5,2),
  IN p_eas DECIMAL(5,2)
)
BEGIN
  IF p_tugas < 0 OR p_ets < 0 OR p_eas < 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bobot komponen tidak boleh negatif';
  END IF;
  IF p_tugas + p_ets + p_eas <> 100 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Total bobot komponen harus tepat 100';
  END IF;

  -- Komponen di luar tiga ini (mis. KUIS lama) dibuang agar total bobot tetap 100.
  DELETE FROM bobot_komponen WHERE prodi_id = p_prodi_id AND komponen NOT IN ('TUGAS', 'ETS', 'EAS');
  INSERT INTO bobot_komponen (prodi_id, komponen, bobot) VALUES
    (p_prodi_id, 'TUGAS', p_tugas),
    (p_prodi_id, 'ETS', p_ets),
    (p_prodi_id, 'EAS', p_eas) AS baru
  ON DUPLICATE KEY UPDATE bobot = baru.bobot;
END
