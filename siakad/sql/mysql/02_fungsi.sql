-- =====================================================================
-- 02_fungsi.sql - stored function
-- Catatan MySQL 8: binary log aktif secara default, sehingga setiap function WAJIB
-- dideklarasikan READS SQL DATA / DETERMINISTIC / NO SQL (lihat README bila muncul error 1418).
-- =====================================================================

-- Membaca angka aturan dari tabel pengaturan_akademik.
CREATE FUNCTION fn_pengaturan_int(p_kunci VARCHAR(50))
RETURNS INT
READS SQL DATA
BEGIN
  DECLARE v_nilai INT DEFAULT NULL;
  SELECT CAST(nilai AS SIGNED) INTO v_nilai
  FROM pengaturan_akademik
  WHERE kunci = p_kunci;
  RETURN v_nilai;
END
-- @@

-- BR-04: batas SKS per semester (saat ini 20 untuk semua mahasiswa).
CREATE FUNCTION fn_max_sks()
RETURNS INT
READS SQL DATA
BEGIN
  RETURN COALESCE(fn_pengaturan_int('max_sks'), 20);
END
-- @@

-- BR-22: semester ke- = jumlah semester reguler sejak angkatan dikurangi semester cuti.
-- Kode semester berformat TTTTJ: J=1 ganjil, J=2 genap, J=3 antara (tidak menambah hitungan).
CREATE FUNCTION fn_semester_ke(p_mahasiswa_id BIGINT)
RETURNS INT
READS SQL DATA
BEGIN
  DECLARE v_angkatan INT DEFAULT NULL;
  DECLARE v_kode CHAR(5) DEFAULT NULL;

  SELECT angkatan INTO v_angkatan FROM mahasiswa WHERE id = p_mahasiswa_id;
  SELECT kode INTO v_kode FROM semester_akademik WHERE is_aktif = 1 LIMIT 1;
  IF v_angkatan IS NULL OR v_kode IS NULL THEN
    RETURN NULL;
  END IF;

  -- Dihitung dari angkatan saja (riwayat cuti per semester tidak disimpan).
  RETURN (CAST(LEFT(v_kode, 4) AS SIGNED) - v_angkatan) * 2
         + IF(RIGHT(v_kode, 1) = '1', 1, 2);
END
-- @@

-- BR-19: IPK memakai nilai TERBAIK per mata kuliah (lihat view v_transkrip).
CREATE FUNCTION fn_ipk(p_mahasiswa_id BIGINT)
RETURNS DECIMAL(4,2)
READS SQL DATA
BEGIN
  DECLARE v_ipk DECIMAL(4,2) DEFAULT NULL;
  SELECT ROUND(SUM(bobot * sks) / NULLIF(SUM(sks), 0), 2) INTO v_ipk
  FROM v_transkrip
  WHERE mahasiswa_id = p_mahasiswa_id;
  RETURN v_ipk;
END
-- @@

-- BR-03: boleh mengisi KRS jika UKT semester itu sudah Lunas.
CREATE FUNCTION fn_boleh_krs(p_mahasiswa_id BIGINT, p_semester_id BIGINT)
RETURNS TINYINT
READS SQL DATA
BEGIN
  DECLARE v_status VARCHAR(10) DEFAULT NULL;

  SELECT status INTO v_status
  FROM tagihan_ukt
  WHERE mahasiswa_id = p_mahasiswa_id AND semester_id = p_semester_id;

  RETURN IF(v_status = 'LUNAS', 1, 0);
END
