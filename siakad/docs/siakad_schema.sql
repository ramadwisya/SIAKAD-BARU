-- =====================================================================
-- SIAKAD Sains Data UPN - skema database lengkap (MySQL 8.0.19+ / 8.4 LTS), 34 tabel, 3 peran
--
-- Isi file ini SETARA dengan database yang dibuat `python manage.py migrate`
-- (model Django + folder sql/mysql). Dipakai untuk: laporan, membuat ERD
-- (MySQL Workbench > Database > Reverse Engineer), dan latihan query.
--
-- PENTING: script ini membuat database TERPISAH bernama `siakad_desain`.
-- Jangan jalankan di database `siakad` yang dipakai Django, karena `migrate`
-- akan gagal dengan error "Table already exists".
--
-- Cara pakai: buka di MySQL Workbench lalu Execute (ikon petir), atau
--   mysql -u root -p < siakad_schema.sql
-- =====================================================================

DROP DATABASE IF EXISTS siakad_desain;
CREATE DATABASE siakad_desain CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE siakad_desain;

-- =====================================================================
-- 1. REFERENSI
-- =====================================================================

CREATE TABLE prodi (
  id        BIGINT       NOT NULL AUTO_INCREMENT,
  kode      VARCHAR(10)  NOT NULL,
  nama      VARCHAR(100) NOT NULL,
  jenjang   VARCHAR(10)  NOT NULL DEFAULT 'S1',
  kaprodi_id BIGINT      NULL COMMENT 'Koordinator Program Studi (FK ke dosen, dipasang setelah tabel dosen)',
  PRIMARY KEY (id),
  UNIQUE KEY uq_prodi_kode (kode)
) ENGINE=InnoDB;

CREATE TABLE semester_akademik (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  kode          VARCHAR(5)  NOT NULL COMMENT 'TTTTJ, mis. 20261 = 2026/2027 Ganjil',
  tahun_ajaran  VARCHAR(9)  NOT NULL,
  jenis         VARCHAR(6)  NOT NULL COMMENT 'GANJIL / GENAP / ANTARA',
  tgl_mulai     DATE        NOT NULL,
  tgl_selesai   DATE        NOT NULL,
  krs_mulai     DATETIME(6) NULL,
  krs_selesai   DATETIME(6) NULL,
  is_aktif      BOOL        NOT NULL DEFAULT 0,
  -- Pengganti partial unique index: bernilai 1 hanya untuk semester aktif, NULL untuk lainnya.
  aktif_kunci   TINYINT AS (IF(is_aktif = 1, 1, NULL)) STORED,
  PRIMARY KEY (id),
  UNIQUE KEY uq_semester_kode (kode),
  UNIQUE KEY uq_semester_satu_aktif (aktif_kunci),
  CONSTRAINT ck_semester_tanggal CHECK (tgl_selesai > tgl_mulai)
) ENGINE=InnoDB;

CREATE TABLE skala_nilai (
  huruf        VARCHAR(2)   NOT NULL,
  batas_bawah  DECIMAL(5,2) NOT NULL,
  batas_atas   DECIMAL(5,2) NOT NULL,
  bobot        DECIMAL(3,2) NOT NULL,
  lulus        BOOL         NOT NULL DEFAULT 1,
  PRIMARY KEY (huruf),
  CONSTRAINT ck_skala_rentang CHECK (batas_bawah >= 0 AND batas_atas <= 100 AND batas_atas >= batas_bawah),
  CONSTRAINT ck_skala_bobot CHECK (bobot >= 0 AND bobot <= 4)
) ENGINE=InnoDB;

CREATE TABLE kelompok_ukt (
  id        BIGINT            NOT NULL AUTO_INCREMENT,
  golongan  SMALLINT UNSIGNED NOT NULL,
  nominal   DECIMAL(12,0)     NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_ukt_golongan (golongan),
  CONSTRAINT ck_ukt_nominal CHECK (nominal > 0)
) ENGINE=InnoDB;

CREATE TABLE pengaturan_akademik (
  kunci       VARCHAR(50)  NOT NULL,
  nilai       VARCHAR(100) NOT NULL,
  keterangan  VARCHAR(200) NOT NULL DEFAULT '',
  PRIMARY KEY (kunci)
) ENGINE=InnoDB;

-- =====================================================================
-- 2. ORANG
-- =====================================================================

CREATE TABLE dosen (
  id              BIGINT       NOT NULL AUTO_INCREMENT,
  nip             VARCHAR(20)  NOT NULL,
  nidn            VARCHAR(20)  NOT NULL DEFAULT '',
  nama            VARCHAR(100) NOT NULL,
  gelar_depan     VARCHAR(20)  NOT NULL DEFAULT '',
  gelar_belakang  VARCHAR(40)  NOT NULL DEFAULT '',
  email           VARCHAR(254) NOT NULL,
  no_hp           VARCHAR(20)  NOT NULL DEFAULT '',
  prodi_id        BIGINT       NOT NULL,
  is_aktif        BOOL         NOT NULL DEFAULT 1,
  PRIMARY KEY (id),
  UNIQUE KEY uq_dosen_nip (nip),
  UNIQUE KEY uq_dosen_email (email),
  CONSTRAINT ck_dosen_email CHECK (email LIKE '%@lecturer.upnjatim.ac.id'),
  CONSTRAINT fk_dosen_prodi FOREIGN KEY (prodi_id) REFERENCES prodi (id)
) ENGINE=InnoDB;

ALTER TABLE prodi
  ADD CONSTRAINT fk_prodi_kaprodi FOREIGN KEY (kaprodi_id) REFERENCES dosen (id) ON DELETE SET NULL;

CREATE TABLE mahasiswa (
  id               BIGINT            NOT NULL AUTO_INCREMENT,
  npm              VARCHAR(11)       NOT NULL,
  nama             VARCHAR(100)      NOT NULL,
  jenis_kelamin    VARCHAR(1)        NOT NULL COMMENT 'L / P',
  tempat_lahir     VARCHAR(60)       NOT NULL DEFAULT '',
  tanggal_lahir    DATE              NULL,
  angkatan         SMALLINT UNSIGNED NOT NULL,
  prodi_id         BIGINT            NOT NULL,
  dosen_wali_id    BIGINT            NOT NULL,
  kelompok_ukt_id  BIGINT            NOT NULL,
  email            VARCHAR(254)      NOT NULL,
  no_hp            VARCHAR(20)       NOT NULL DEFAULT '',
  alamat           LONGTEXT          NOT NULL,
  status           VARCHAR(8)        NOT NULL DEFAULT 'AKTIF' COMMENT 'AKTIF / CUTI / NONAKTIF / LULUS / DO',
  PRIMARY KEY (id),
  UNIQUE KEY uq_mahasiswa_npm (npm),
  UNIQUE KEY uq_mahasiswa_email (email),
  KEY ix_mahasiswa_angkatan (angkatan, status),
  CONSTRAINT ck_mahasiswa_email CHECK (email LIKE '%@student.upnjatim.ac.id'),
  CONSTRAINT fk_mahasiswa_prodi FOREIGN KEY (prodi_id) REFERENCES prodi (id),
  CONSTRAINT fk_mahasiswa_wali FOREIGN KEY (dosen_wali_id) REFERENCES dosen (id),
  CONSTRAINT fk_mahasiswa_ukt FOREIGN KEY (kelompok_ukt_id) REFERENCES kelompok_ukt (id)
) ENGINE=InnoDB;

-- =====================================================================
-- 3. KURIKULUM
-- =====================================================================

CREATE TABLE mata_kuliah (
  kode            VARCHAR(10)       NOT NULL,
  nama            VARCHAR(100)      NOT NULL,
  sks             SMALLINT UNSIGNED NOT NULL,
  jenis           VARCHAR(3)        NOT NULL COMMENT 'MKR / MKU',
  semester_paket  SMALLINT UNSIGNED NOT NULL,
  prodi_id        BIGINT            NULL COMMENT 'NULL untuk MKU (lintas prodi)',
  PRIMARY KEY (kode),
  CONSTRAINT ck_mk_sks CHECK (sks BETWEEN 1 AND 6),
  CONSTRAINT ck_mk_paket CHECK (semester_paket BETWEEN 1 AND 14),
  CONSTRAINT fk_mk_prodi FOREIGN KEY (prodi_id) REFERENCES prodi (id)
) ENGINE=InnoDB;

CREATE TABLE prasyarat_mk (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  mata_kuliah_id  VARCHAR(10) NOT NULL,
  prasyarat_id    VARCHAR(10) NOT NULL,
  nilai_minimal   VARCHAR(2)  NOT NULL DEFAULT 'D',
  PRIMARY KEY (id),
  UNIQUE KEY uq_prasyarat (mata_kuliah_id, prasyarat_id),
  CONSTRAINT ck_prasyarat_beda CHECK (mata_kuliah_id <> prasyarat_id),
  CONSTRAINT fk_prasyarat_mk FOREIGN KEY (mata_kuliah_id) REFERENCES mata_kuliah (kode),
  CONSTRAINT fk_prasyarat_syarat FOREIGN KEY (prasyarat_id) REFERENCES mata_kuliah (kode),
  CONSTRAINT fk_prasyarat_nilai FOREIGN KEY (nilai_minimal) REFERENCES skala_nilai (huruf)
) ENGINE=InnoDB;

CREATE TABLE kelas (
  id              BIGINT            NOT NULL AUTO_INCREMENT,
  mata_kuliah_id  VARCHAR(10)       NOT NULL,
  semester_id     BIGINT            NOT NULL,
  kode_kelas      VARCHAR(10)       NOT NULL,
  kuota           SMALLINT UNSIGNED NOT NULL DEFAULT 50,
  hari            SMALLINT UNSIGNED NOT NULL COMMENT '1 = Senin ... 6 = Sabtu',
  jam_mulai       TIME(6)           NOT NULL,
  jam_selesai     TIME(6)           NOT NULL,
  ruang           VARCHAR(20)       NOT NULL DEFAULT '',
  grup_qr         VARCHAR(255)      NOT NULL DEFAULT '' COMMENT 'file QR grup WhatsApp kelas',
  grup_tautan     VARCHAR(200)      NOT NULL DEFAULT '',
  grup_catatan    VARCHAR(200)      NOT NULL DEFAULT '',
  grup_diperbarui_at DATETIME(6)    NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_kelas (mata_kuliah_id, semester_id, kode_kelas),
  CONSTRAINT ck_kelas_jam CHECK (jam_selesai > jam_mulai),
  CONSTRAINT ck_kelas_kuota CHECK (kuota > 0),
  CONSTRAINT fk_kelas_mk FOREIGN KEY (mata_kuliah_id) REFERENCES mata_kuliah (kode),
  CONSTRAINT fk_kelas_semester FOREIGN KEY (semester_id) REFERENCES semester_akademik (id)
) ENGINE=InnoDB;

CREATE TABLE kelas_dosen (
  id        BIGINT      NOT NULL AUTO_INCREMENT,
  kelas_id  BIGINT      NOT NULL,
  dosen_id  BIGINT      NOT NULL,
  peran     VARCHAR(11) NOT NULL DEFAULT 'KOORDINATOR' COMMENT 'KOORDINATOR / ANGGOTA',
  PRIMARY KEY (id),
  UNIQUE KEY uq_kelas_dosen (kelas_id, dosen_id),
  CONSTRAINT fk_kd_kelas FOREIGN KEY (kelas_id) REFERENCES kelas (id),
  CONSTRAINT fk_kd_dosen FOREIGN KEY (dosen_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

-- =====================================================================
-- 4. AKUN & KEAMANAN
-- (Django juga membuat auth_group, auth_permission, akun_groups, akun_user_permissions,
--  django_session, dll. Tabel bawaan itu tidak dimasukkan ke ERD.)
-- =====================================================================

CREATE TABLE akun (
  id               BIGINT            NOT NULL AUTO_INCREMENT,
  password         VARCHAR(128)      NOT NULL COMMENT 'hash PBKDF2; diawali ! = belum bisa login',
  last_login       DATETIME(6)       NULL,
  is_superuser     BOOL              NOT NULL DEFAULT 0,
  username         VARCHAR(30)       NOT NULL COMMENT 'NPM / NIP',
  email            VARCHAR(254)      NOT NULL,
  mahasiswa_id     BIGINT            NULL,
  dosen_id         BIGINT            NULL,
  is_active        BOOL              NOT NULL DEFAULT 0,
  is_staff         BOOL              NOT NULL DEFAULT 0,
  diaktivasi_at    DATETIME(6)       NULL,
  gagal_login      SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  terkunci_sampai  DATETIME(6)       NULL,
  dibuat_at        DATETIME(6)       NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_akun_username (username),
  UNIQUE KEY uq_akun_email (email),
  UNIQUE KEY uq_akun_mahasiswa (mahasiswa_id),
  UNIQUE KEY uq_akun_dosen (dosen_id),
  -- Satu akun paling banyak terhubung ke satu identitas. Di MySQL boolean bernilai 0/1.
  CONSTRAINT ck_akun_satu_identitas
    CHECK ((mahasiswa_id IS NOT NULL) + (dosen_id IS NOT NULL) <= 1),
  CONSTRAINT fk_akun_mahasiswa FOREIGN KEY (mahasiswa_id) REFERENCES mahasiswa (id),
  CONSTRAINT fk_akun_dosen FOREIGN KEY (dosen_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

CREATE TABLE otp_token (
  id           BIGINT            NOT NULL AUTO_INCREMENT,
  akun_id      BIGINT            NOT NULL,
  tujuan       VARCHAR(8)        NOT NULL COMMENT 'RESET (lupa password)',
  kode_hash    VARCHAR(128)      NOT NULL COMMENT 'kode OTP tidak pernah disimpan polos',
  kedaluwarsa  DATETIME(6)       NOT NULL,
  percobaan    SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  dipakai_at   DATETIME(6)       NULL,
  dibuat_at    DATETIME(6)       NOT NULL,
  PRIMARY KEY (id),
  KEY ix_otp_akun (akun_id, tujuan, dibuat_at),
  CONSTRAINT fk_otp_akun FOREIGN KEY (akun_id) REFERENCES akun (id)
) ENGINE=InnoDB;

CREATE TABLE audit_log (
  id         BIGINT       NOT NULL AUTO_INCREMENT,
  tabel      VARCHAR(64)  NOT NULL,
  record_id  VARCHAR(64)  NOT NULL,
  aksi       VARCHAR(10)  NOT NULL,
  data_lama  JSON         NULL,
  data_baru  JSON         NULL,
  oleh       VARCHAR(100) NULL COMMENT 'NPM/NIP dari variabel sesi @app_user',
  waktu      DATETIME(6)  NOT NULL,
  PRIMARY KEY (id),
  KEY ix_audit_record (tabel, record_id)
) ENGINE=InnoDB;

-- Proposal 2.1: lebih dari 3 kali gagal login dari satu IP -> IP diblokir 15 menit (tabel ini),
-- dan akun dikunci (akun.terkunci_sampai). Login berhasil mengatur ulang penghitung.
CREATE TABLE blokir_ip (
  id               BIGINT            NOT NULL AUTO_INCREMENT,
  ip               CHAR(39)          NOT NULL COMMENT 'IPv4 / IPv6 (REMOTE_ADDR)',
  gagal            SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  gagal_terakhir   DATETIME(6)       NULL,
  diblokir_sampai  DATETIME(6)       NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_blokir_ip (ip)
) ENGINE=InnoDB;

-- =====================================================================
-- 5. KRS & NILAI
-- =====================================================================

CREATE TABLE krs (
  id                  BIGINT            NOT NULL AUTO_INCREMENT,
  mahasiswa_id        BIGINT            NOT NULL,
  semester_id         BIGINT            NOT NULL,
  status              VARCHAR(9)        NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT / DIAJUKAN / DISETUJUI / REVISI',
  total_sks           SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  diajukan_at         DATETIME(6)       NULL,
  diputuskan_at       DATETIME(6)       NULL,
  diputuskan_oleh_id  BIGINT            NULL COMMENT 'dosen wali',
  catatan             LONGTEXT          NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_krs_mahasiswa_semester (mahasiswa_id, semester_id),
  KEY ix_krs_semester_status (semester_id, status),
  CONSTRAINT fk_krs_mahasiswa FOREIGN KEY (mahasiswa_id) REFERENCES mahasiswa (id),
  CONSTRAINT fk_krs_semester FOREIGN KEY (semester_id) REFERENCES semester_akademik (id),
  CONSTRAINT fk_krs_dosen FOREIGN KEY (diputuskan_oleh_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

CREATE TABLE krs_detail (
  id        BIGINT NOT NULL AUTO_INCREMENT,
  krs_id    BIGINT NOT NULL,
  kelas_id  BIGINT NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_krs_detail (krs_id, kelas_id),
  CONSTRAINT fk_krsd_krs FOREIGN KEY (krs_id) REFERENCES krs (id),
  CONSTRAINT fk_krsd_kelas FOREIGN KEY (kelas_id) REFERENCES kelas (id)
) ENGINE=InnoDB;

CREATE TABLE bobot_komponen (
  id        BIGINT       NOT NULL AUTO_INCREMENT,
  prodi_id  BIGINT       NOT NULL,
  komponen  VARCHAR(5)   NOT NULL COMMENT 'TUGAS / KUIS / ETS / EAS',
  bobot     DECIMAL(5,2) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_bobot_komponen (prodi_id, komponen),
  CONSTRAINT ck_bobot_rentang CHECK (bobot >= 0 AND bobot <= 100),
  CONSTRAINT fk_bobot_prodi FOREIGN KEY (prodi_id) REFERENCES prodi (id)
) ENGINE=InnoDB;

CREATE TABLE nilai_komponen (
  id               BIGINT       NOT NULL AUTO_INCREMENT,
  krs_detail_id    BIGINT       NOT NULL,
  komponen         VARCHAR(5)   NOT NULL COMMENT 'TUGAS / KUIS / ETS / EAS',
  nilai            DECIMAL(5,2) NOT NULL,
  diinput_oleh_id  BIGINT       NULL,
  diinput_at       DATETIME(6)  NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_nilai_komponen (krs_detail_id, komponen),
  CONSTRAINT ck_nilai_komponen_rentang CHECK (nilai >= 0 AND nilai <= 100),
  CONSTRAINT fk_nk_krsd FOREIGN KEY (krs_detail_id) REFERENCES krs_detail (id),
  CONSTRAINT fk_nk_dosen FOREIGN KEY (diinput_oleh_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

CREATE TABLE nilai (
  krs_detail_id  BIGINT       NOT NULL COMMENT 'PK sekaligus FK (relasi 1:1)',
  nilai_angka    DECIMAL(5,2) NULL COMMENT 'diisi sp_hitung_nilai_akhir',
  huruf          VARCHAR(2)   NULL COMMENT 'diisi trigger dari skala_nilai',
  bobot          DECIMAL(3,2) NULL,
  dikunci        BOOL         NOT NULL DEFAULT 0,
  diperbarui_at  DATETIME(6)  NULL,
  PRIMARY KEY (krs_detail_id),
  CONSTRAINT ck_nilai_rentang CHECK (nilai_angka IS NULL OR (nilai_angka >= 0 AND nilai_angka <= 100)),
  CONSTRAINT fk_nilai_krsd FOREIGN KEY (krs_detail_id) REFERENCES krs_detail (id),
  CONSTRAINT fk_nilai_huruf FOREIGN KEY (huruf) REFERENCES skala_nilai (huruf)
) ENGINE=InnoDB;

-- =====================================================================
-- 6. KEUANGAN
-- =====================================================================

CREATE TABLE tagihan_ukt (
  id            BIGINT        NOT NULL AUTO_INCREMENT,
  mahasiswa_id  BIGINT        NOT NULL,
  semester_id   BIGINT        NOT NULL,
  nominal       DECIMAL(12,0) NOT NULL,
  no_va         VARCHAR(20)   NOT NULL COMMENT 'nomor virtual account',
  jatuh_tempo   DATE          NOT NULL,
  status        VARCHAR(7)    NOT NULL DEFAULT 'BELUM' COMMENT 'BELUM / LUNAS (LUNAS diisi trigger)',
  lunas_at      DATETIME(6)   NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_tagihan_va (no_va),
  UNIQUE KEY uq_tagihan_mahasiswa_semester (mahasiswa_id, semester_id),
  CONSTRAINT ck_tagihan_nominal CHECK (nominal >= 0),
  CONSTRAINT fk_tagihan_mahasiswa FOREIGN KEY (mahasiswa_id) REFERENCES mahasiswa (id),
  CONSTRAINT fk_tagihan_semester FOREIGN KEY (semester_id) REFERENCES semester_akademik (id)
) ENGINE=InnoDB;

CREATE TABLE pembayaran (
  id               BIGINT        NOT NULL AUTO_INCREMENT,
  tagihan_id       BIGINT        NOT NULL,
  bank             VARCHAR(30)   NOT NULL,
  no_referensi     VARCHAR(40)   NOT NULL,
  jumlah           DECIMAL(12,0) NOT NULL,
  dibayar_at       DATETIME(6)   NOT NULL,
  dicatat_oleh_id  BIGINT        NULL COMMENT 'akun Superadmin yang mencatat',
  dibuat_at        DATETIME(6)   NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_pembayaran_ref (no_referensi),
  CONSTRAINT ck_pembayaran_jumlah CHECK (jumlah > 0),
  CONSTRAINT fk_bayar_tagihan FOREIGN KEY (tagihan_id) REFERENCES tagihan_ukt (id),
  CONSTRAINT fk_bayar_akun FOREIGN KEY (dicatat_oleh_id) REFERENCES akun (id)
) ENGINE=InnoDB;

-- =====================================================================
-- 7. KOMUNIKASI
-- =====================================================================

CREATE TABLE pengumuman (
  id          BIGINT       NOT NULL AUTO_INCREMENT,
  judul       VARCHAR(200) NOT NULL,
  isi         LONGTEXT     NOT NULL,
  kategori    VARCHAR(8)   NOT NULL DEFAULT 'UMUM' COMMENT 'AKADEMIK / UJIAN / KEUANGAN / UMUM',
  lingkup     VARCHAR(7)   NOT NULL DEFAULT 'JURUSAN' COMMENT 'JURUSAN / KELAS',
  kelas_id    BIGINT       NULL,
  is_pinned   BOOL         NOT NULL DEFAULT 0,
  publish_at  DATETIME(6)  NOT NULL,
  expired_at  DATETIME(6)  NULL,
  penulis_id  BIGINT       NULL,
  lampiran    VARCHAR(100) NOT NULL DEFAULT '',
  PRIMARY KEY (id),
  KEY ix_pengumuman_tayang (lingkup, publish_at),
  CONSTRAINT ck_pengumuman_lingkup
    CHECK ((lingkup = 'KELAS' AND kelas_id IS NOT NULL) OR (lingkup = 'JURUSAN' AND kelas_id IS NULL)),
  CONSTRAINT fk_pengumuman_kelas FOREIGN KEY (kelas_id) REFERENCES kelas (id),
  CONSTRAINT fk_pengumuman_akun FOREIGN KEY (penulis_id) REFERENCES akun (id)
) ENGINE=InnoDB;

CREATE TABLE notifikasi (
  id         BIGINT       NOT NULL AUTO_INCREMENT,
  akun_id    BIGINT       NOT NULL,
  judul      VARCHAR(200) NOT NULL,
  isi        LONGTEXT     NOT NULL,
  tautan     VARCHAR(200) NOT NULL DEFAULT '',
  tipe       VARCHAR(20)  NOT NULL DEFAULT 'UMUM',
  dibaca_at  DATETIME(6)  NULL,
  dibuat_at  DATETIME(6)  NOT NULL,
  PRIMARY KEY (id),
  KEY ix_notifikasi_akun (akun_id, dibaca_at),
  CONSTRAINT fk_notifikasi_akun FOREIGN KEY (akun_id) REFERENCES akun (id)
) ENGINE=InnoDB;

CREATE TABLE antrean_email (
  id           BIGINT            NOT NULL AUTO_INCREMENT,
  ke           VARCHAR(254)      NOT NULL,
  subjek       VARCHAR(200)      NOT NULL,
  isi_teks     LONGTEXT          NOT NULL,
  isi_html     LONGTEXT          NOT NULL,
  status       VARCHAR(8)        NOT NULL DEFAULT 'PENDING' COMMENT 'PENDING / TERKIRIM / GAGAL',
  percobaan    SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  error        LONGTEXT          NOT NULL,
  dibuat_at    DATETIME(6)       NOT NULL,
  terkirim_at  DATETIME(6)       NULL,
  PRIMARY KEY (id),
  KEY ix_antrean_status (status, dibuat_at)
) ENGINE=InnoDB;

CREATE TABLE preferensi_notifikasi (
  akun_id              BIGINT NOT NULL,
  email_tugas          BOOL   NOT NULL DEFAULT 1,
  email_kuis           BOOL   NOT NULL DEFAULT 1,
  email_materi_digest  BOOL   NOT NULL DEFAULT 1,
  email_pengingat      BOOL   NOT NULL DEFAULT 1,
  PRIMARY KEY (akun_id),
  CONSTRAINT fk_preferensi_akun FOREIGN KEY (akun_id) REFERENCES akun (id)
) ENGINE=InnoDB;


-- =====================================================================
-- 8. FUNCTION  (sumber: sql/mysql/02_fungsi.sql)
-- =====================================================================

DELIMITER $$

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
$$

CREATE FUNCTION fn_max_sks()
RETURNS INT
READS SQL DATA
BEGIN
  RETURN COALESCE(fn_pengaturan_int('max_sks'), 20);
END
$$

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
$$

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
$$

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
$$

DELIMITER ;

-- =====================================================================
-- 9. VIEW  (sumber: sql/mysql/03_view.sql)
-- =====================================================================

CREATE OR REPLACE VIEW v_transkrip AS
SELECT t.mahasiswa_id, t.mk_kode, t.mk_nama, t.jenis_mk, t.sks, t.huruf, t.bobot, t.lulus, t.semester_kode
FROM (
  SELECT k.mahasiswa_id,
         mk.kode AS mk_kode,
         mk.nama AS mk_nama,
         mk.jenis AS jenis_mk,
         mk.sks,
         n.huruf,
         n.bobot,
         sn.lulus,
         s.kode AS semester_kode,
         ROW_NUMBER() OVER (PARTITION BY k.mahasiswa_id, mk.kode ORDER BY n.bobot DESC, s.kode DESC) AS urutan
  FROM krs k
  JOIN semester_akademik s ON s.id = k.semester_id
  JOIN krs_detail kd ON kd.krs_id = k.id
  JOIN kelas kl ON kl.id = kd.kelas_id
  JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
  JOIN nilai n ON n.krs_detail_id = kd.id
  JOIN skala_nilai sn ON sn.huruf = n.huruf
  WHERE k.status = 'DISETUJUI' AND n.dikunci = 1
) t
WHERE t.urutan = 1;

CREATE OR REPLACE VIEW v_ips_semester AS
SELECT k.mahasiswa_id,
       k.semester_id,
       s.kode AS semester_kode,
       s.tahun_ajaran,
       s.jenis,
       SUM(mk.sks) AS sks_diambil,
       SUM(IF(sn.lulus = 1, mk.sks, 0)) AS sks_lulus,
       ROUND(SUM(n.bobot * mk.sks) / NULLIF(SUM(mk.sks), 0), 2) AS ips
FROM krs k
JOIN semester_akademik s ON s.id = k.semester_id
JOIN krs_detail kd ON kd.krs_id = k.id
JOIN kelas kl ON kl.id = kd.kelas_id
JOIN mata_kuliah mk ON mk.kode = kl.mata_kuliah_id
JOIN nilai n ON n.krs_detail_id = kd.id
JOIN skala_nilai sn ON sn.huruf = n.huruf
WHERE k.status = 'DISETUJUI' AND n.dikunci = 1
GROUP BY k.mahasiswa_id, k.semester_id, s.kode, s.tahun_ajaran, s.jenis;

CREATE OR REPLACE VIEW v_distribusi_huruf AS
SELECT k.mahasiswa_id, s.kode AS semester_kode, n.huruf, COUNT(*) AS jumlah
FROM krs k
JOIN semester_akademik s ON s.id = k.semester_id
JOIN krs_detail kd ON kd.krs_id = k.id
JOIN nilai n ON n.krs_detail_id = kd.id
WHERE k.status = 'DISETUJUI' AND n.dikunci = 1 AND n.huruf IS NOT NULL
GROUP BY k.mahasiswa_id, s.kode, n.huruf;

CREATE OR REPLACE VIEW v_status_registrasi AS
SELECT t.mahasiswa_id,
       t.semester_id,
       s.kode AS semester_kode,
       t.id AS tagihan_id,
       t.nominal,
       t.no_va,
       t.jatuh_tempo,
       t.status AS status_ukt,
       k.status AS status_krs,
       IF(t.status = 'LUNAS' AND k.status = 'DISETUJUI', 1, 0) AS boleh_cetak_bukti
FROM tagihan_ukt t
JOIN semester_akademik s ON s.id = t.semester_id
LEFT JOIN krs k ON k.mahasiswa_id = t.mahasiswa_id AND k.semester_id = t.semester_id;

CREATE OR REPLACE VIEW v_ringkasan_mahasiswa AS
SELECT m.id AS mahasiswa_id,
       m.npm,
       m.nama,
       m.status,
       m.angkatan,
       fn_semester_ke(m.id) AS semester_ke,
       fn_ipk(m.id) AS ipk,
       (SELECT COALESCE(SUM(vt.sks), 0) FROM v_transkrip vt WHERE vt.mahasiswa_id = m.id AND vt.lulus = 1) AS sks_lulus
FROM mahasiswa m;


-- =====================================================================
-- 10. PROCEDURE  (sumber: sql/mysql/04_prosedur.sql)
-- =====================================================================

DELIMITER $$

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
  VALUES (p_krs_detail_id, IF(v_jumlah = 4, ROUND(v_total, 2), NULL), 0, UTC_TIMESTAMP(6)) AS baru
  ON DUPLICATE KEY UPDATE nilai_angka = baru.nilai_angka, diperbarui_at = baru.diperbarui_at;
END
$$

CREATE PROCEDURE sp_set_bobot_prodi(
  IN p_prodi_id BIGINT,
  IN p_tugas DECIMAL(5,2),
  IN p_kuis DECIMAL(5,2),
  IN p_ets DECIMAL(5,2),
  IN p_eas DECIMAL(5,2)
)
BEGIN
  IF p_tugas < 0 OR p_kuis < 0 OR p_ets < 0 OR p_eas < 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bobot komponen tidak boleh negatif';
  END IF;
  IF p_tugas + p_kuis + p_ets + p_eas <> 100 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Total bobot komponen harus tepat 100';
  END IF;

  INSERT INTO bobot_komponen (prodi_id, komponen, bobot) VALUES
    (p_prodi_id, 'TUGAS', p_tugas),
    (p_prodi_id, 'KUIS', p_kuis),
    (p_prodi_id, 'ETS', p_ets),
    (p_prodi_id, 'EAS', p_eas) AS baru
  ON DUPLICATE KEY UPDATE bobot = baru.bobot;
END
$$

DELIMITER ;

-- =====================================================================
-- 11. TRIGGER  (sumber: sql/mysql/05_trigger.sql)
-- =====================================================================

DELIMITER $$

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
$$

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
$$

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
$$

CREATE TRIGGER trg_nilai_komponen_bi
BEFORE INSERT ON nilai_komponen
FOR EACH ROW
BEGIN
  IF EXISTS (SELECT 1 FROM nilai WHERE krs_detail_id = NEW.krs_detail_id AND dikunci = 1) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Nilai mata kuliah ini sudah dikunci';
  END IF;
END
$$

CREATE TRIGGER trg_nilai_komponen_bu
BEFORE UPDATE ON nilai_komponen
FOR EACH ROW
BEGIN
  IF EXISTS (SELECT 1 FROM nilai WHERE krs_detail_id = NEW.krs_detail_id AND dikunci = 1) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Nilai mata kuliah ini sudah dikunci';
  END IF;
END
$$

CREATE TRIGGER trg_nilai_komponen_ai
AFTER INSERT ON nilai_komponen
FOR EACH ROW
BEGIN
  CALL sp_hitung_nilai_akhir(NEW.krs_detail_id);
END
$$

CREATE TRIGGER trg_nilai_komponen_au
AFTER UPDATE ON nilai_komponen
FOR EACH ROW
BEGIN
  CALL sp_hitung_nilai_akhir(NEW.krs_detail_id);
END
$$

CREATE TRIGGER trg_nilai_komponen_ad
AFTER DELETE ON nilai_komponen
FOR EACH ROW
BEGIN
  CALL sp_hitung_nilai_akhir(OLD.krs_detail_id);
END
$$

CREATE TRIGGER trg_pembayaran_bi
BEFORE INSERT ON pembayaran
FOR EACH ROW
BEGIN
  IF (SELECT status FROM tagihan_ukt WHERE id = NEW.tagihan_id) = 'LUNAS' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Tagihan UKT ini sudah lunas';
  END IF;
END
$$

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
$$

DELIMITER ;

-- =====================================================================
-- 8. AKADEMIK (LMS) TAHAP 1: topik, materi, pertemuan, presensi
--    Tabel dari apps/akademik/models.py, objek dari sql/mysql/06_akademik.sql
-- =====================================================================

CREATE TABLE topik (
  id        BIGINT            NOT NULL AUTO_INCREMENT,
  kelas_id  BIGINT            NOT NULL,
  judul     VARCHAR(150)      NOT NULL,
  urutan    SMALLINT UNSIGNED NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_topik_urutan (kelas_id, urutan),
  CONSTRAINT fk_topik_kelas FOREIGN KEY (kelas_id) REFERENCES kelas (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE materi (
  id                BIGINT       NOT NULL AUTO_INCREMENT,
  topik_id          BIGINT       NOT NULL,
  judul             VARCHAR(150) NOT NULL,
  tipe              VARCHAR(4)   NOT NULL COMMENT 'FILE / LINK',
  file              VARCHAR(255) NOT NULL DEFAULT '' COMMENT 'path di folder media/materi/<kelas_id>/',
  url               VARCHAR(500) NOT NULL DEFAULT '',
  diunggah_oleh_id  BIGINT       NULL,
  dibuat_at         DATETIME(6)  NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT ck_materi_isi CHECK ((tipe = 'FILE' AND file <> '') OR (tipe = 'LINK' AND url <> '')),
  CONSTRAINT fk_materi_topik FOREIGN KEY (topik_id) REFERENCES topik (id) ON DELETE CASCADE,
  CONSTRAINT fk_materi_dosen FOREIGN KEY (diunggah_oleh_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

CREATE TABLE pertemuan (
  id               BIGINT            NOT NULL AUTO_INCREMENT,
  kelas_id         BIGINT            NOT NULL,
  pertemuan_ke     SMALLINT UNSIGNED NOT NULL,
  tanggal          DATE              NOT NULL,
  topik            VARCHAR(200)      NOT NULL DEFAULT '',
  status           VARCHAR(11)       NOT NULL DEFAULT 'DIJADWALKAN' COMMENT 'DIJADWALKAN / SELESAI',
  dicatat_oleh_id  BIGINT            NULL,
  diperbarui_at    DATETIME(6)       NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_pertemuan (kelas_id, pertemuan_ke),
  CONSTRAINT ck_pertemuan_ke CHECK (pertemuan_ke BETWEEN 1 AND 15),
  CONSTRAINT fk_pertemuan_kelas FOREIGN KEY (kelas_id) REFERENCES kelas (id) ON DELETE CASCADE,
  CONSTRAINT fk_pertemuan_dosen FOREIGN KEY (dicatat_oleh_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

CREATE TABLE presensi (
  id               BIGINT      NOT NULL AUTO_INCREMENT,
  pertemuan_id     BIGINT      NOT NULL,
  mahasiswa_id     BIGINT      NOT NULL,
  status           VARCHAR(1)  NOT NULL COMMENT 'H hadir / I izin / S sakit / A alpa',
  dicatat_oleh_id  BIGINT      NULL,
  diubah_at        DATETIME(6) NOT NULL,
  PRIMARY KEY (id),
  -- Kunci alami (pertemuan, mahasiswa) dijaga UNIQUE; PK surrogate dipakai karena Django
  -- belum mendukung penuh primary key gabungan di admin dan relasi.
  UNIQUE KEY uq_presensi (pertemuan_id, mahasiswa_id),
  CONSTRAINT ck_presensi_status CHECK (status IN ('H', 'I', 'S', 'A')),
  CONSTRAINT fk_presensi_pertemuan FOREIGN KEY (pertemuan_id) REFERENCES pertemuan (id) ON DELETE CASCADE,
  CONSTRAINT fk_presensi_mahasiswa FOREIGN KEY (mahasiswa_id) REFERENCES mahasiswa (id),
  CONSTRAINT fk_presensi_dosen FOREIGN KEY (dicatat_oleh_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

DELIMITER $$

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
$$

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
$$

-- BR-12: layak mendaftar ETS/EAS jika kehadiran >= min_hadir_ujian_persen (default 80).
-- Dipakai nanti oleh sp_daftar_ujian (modul Ujian).
CREATE FUNCTION fn_layak_ujian(p_mahasiswa_id BIGINT, p_kelas_id BIGINT)
RETURNS TINYINT
READS SQL DATA
BEGIN
  RETURN IF(fn_persen_hadir(p_mahasiswa_id, p_kelas_id) >= COALESCE(fn_pengaturan_int('min_hadir_ujian_persen'), 80), 1, 0);
END
$$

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
$$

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
$$

-- Baris presensi tidak boleh dipindah ke pertemuan atau mahasiswa lain; yang boleh diubah hanya status.
CREATE TRIGGER trg_presensi_bu
BEFORE UPDATE ON presensi
FOR EACH ROW
BEGIN
  IF NEW.pertemuan_id <> OLD.pertemuan_id OR NEW.mahasiswa_id <> OLD.mahasiswa_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Pertemuan dan mahasiswa pada presensi tidak bisa diubah';
  END IF;
END
$$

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
$$

DELIMITER ;

-- =====================================================================
-- 9. ANALITIK TAHAP 5 (sql/mysql/07_analitik.sql): peringatan kehadiran, line chart,
--    progres studi (CTE rekursif), tren IPS (LAG), mahasiswa berisiko
-- =====================================================================

-- mahasiswa berisiko, tren IPS perwalian.
-- Dipasang oleh apps/dbobjects/migrations/0003_objek_analitik.py (setelah 06_akademik.sql).
-- Teknik yang dipamerkan: window function (SUM OVER, ROW_NUMBER, LAG), CTE rekursif, view bertingkat.
-- Angka aturan dibaca dari pengaturan_akademik lewat fn_pengaturan_int (bawaan bila kunci belum ada).
-- =====================================================================

-- Peringatan kehadiran dini: berapa kali lagi mahasiswa BOLEH absen agar tetap memenuhi syarat ujian.
--   syarat_hadir  = CEIL(min_hadir% x jumlah_pertemuan)       -> 12 dari 15
--   boleh_absen   = (hadir+izin+sakit) + sisa_pertemuan - syarat_hadir   (negatif = sudah tidak mungkin)
--   tingkat       = KRITIS (< 80%), WASPADA (< 85%), AMAN
CREATE OR REPLACE VIEW v_peringatan_hadir AS
SELECT r.kelas_id,
       r.mahasiswa_id,
       r.semester_id,
       r.pertemuan_selesai,
       r.hadir + r.izin + r.sakit AS hadir_total,
       r.alpa,
       r.persen_hadir,
       r.layak_ujian,
       a.jumlah - r.pertemuan_selesai AS sisa_pertemuan,
       CEIL(a.min_hadir * a.jumlah / 100) AS syarat_hadir,
       (r.hadir + r.izin + r.sakit) + (a.jumlah - r.pertemuan_selesai) - CEIL(a.min_hadir * a.jumlah / 100) AS boleh_absen,
       CASE
         WHEN r.persen_hadir < a.min_hadir THEN 'KRITIS'
         WHEN r.persen_hadir < a.waspada THEN 'WASPADA'
         ELSE 'AMAN'
       END AS tingkat
FROM v_rekap_presensi r
CROSS JOIN (
  SELECT COALESCE(fn_pengaturan_int('jumlah_pertemuan'), 15) AS jumlah,
         COALESCE(fn_pengaturan_int('min_hadir_ujian_persen'), 80) AS min_hadir,
         COALESCE(fn_pengaturan_int('ambang_waspada_hadir_persen'), 85) AS waspada
) a;

-- Data line chart kehadiran: persentase kumulatif dari pertemuan 1 sampai pertemuan ke-n.
-- Window function SUM() OVER (... ORDER BY pertemuan_ke) menjumlah kehadiran secara berjalan.
CREATE OR REPLACE VIEW v_presensi_kumulatif AS
SELECT x.kelas_id,
       x.mahasiswa_id,
       x.pertemuan_ke,
       x.tanggal,
       x.status,
       x.hadir_kumulatif,
       ROUND(100 * x.hadir_kumulatif / x.pertemuan_ke_urut, 1) AS persen_kumulatif
FROM (
  SELECT pk.kelas_id,
         pk.mahasiswa_id,
         pt.pertemuan_ke,
         pt.tanggal,
         COALESCE(pr.status, 'A') AS status,
         SUM(IF(pr.status IN ('H', 'I', 'S'), 1, 0))
           OVER (PARTITION BY pk.kelas_id, pk.mahasiswa_id ORDER BY pt.pertemuan_ke) AS hadir_kumulatif,
         ROW_NUMBER()
           OVER (PARTITION BY pk.kelas_id, pk.mahasiswa_id ORDER BY pt.pertemuan_ke) AS pertemuan_ke_urut
  FROM v_peserta_kelas pk
  JOIN pertemuan pt ON pt.kelas_id = pk.kelas_id AND pt.status = 'SELESAI'
  LEFT JOIN presensi pr ON pr.pertemuan_id = pt.id AND pr.mahasiswa_id = pk.mahasiswa_id
) x;

-- Rantai prasyarat berantai dengan CTE REKURSIF.
-- Contoh: Deep Learning <- Machine Learning <- Statistika Regresi <- Probabilitas <- Statistika Dasar.
-- kedalaman 1 = prasyarat langsung; jalur = urutan dari prasyarat paling dasar ke mata kuliah tujuan.
CREATE OR REPLACE VIEW v_rantai_prasyarat AS
WITH RECURSIVE rantai (mata_kuliah_id, prasyarat_id, kedalaman, jalur) AS (
  SELECT p.mata_kuliah_id,
         p.prasyarat_id,
         1,
         CAST(CONCAT(p.prasyarat_id, '>', p.mata_kuliah_id) AS CHAR(500))
  FROM prasyarat_mk p
  UNION ALL
  SELECT r.mata_kuliah_id,
         p.prasyarat_id,
         r.kedalaman + 1,
         CONCAT(p.prasyarat_id, '>', r.jalur)
  FROM rantai r
  JOIN prasyarat_mk p ON p.mata_kuliah_id = r.prasyarat_id
  WHERE r.kedalaman < 10   -- pengaman bila data prasyarat tidak sengaja melingkar
)
SELECT mata_kuliah_id, prasyarat_id, kedalaman, jalur
FROM rantai;

-- Status setiap mata kuliah kurikulum prodi untuk setiap mahasiswa:
--   LULUS (nilai terbaik lulus), ULANG (pernah diambil tapi tidak lulus),
--   DIAMBIL (ada di KRS semester aktif yang diajukan/disetujui), BELUM.
CREATE OR REPLACE VIEW v_progres_studi AS
SELECT m.id AS mahasiswa_id,
       mk.kode AS mk_kode,
       mk.nama AS mk_nama,
       mk.sks,
       mk.jenis,
       mk.semester_paket,
       t.huruf,
       CASE
         WHEN t.lulus = 1 THEN 'LULUS'
         WHEN t.lulus = 0 THEN 'ULANG'
         WHEN EXISTS (
           SELECT 1
           FROM krs k
           JOIN semester_akademik s ON s.id = k.semester_id AND s.is_aktif = 1
           JOIN krs_detail kd ON kd.krs_id = k.id
           JOIN kelas kl ON kl.id = kd.kelas_id
           WHERE k.mahasiswa_id = m.id AND kl.mata_kuliah_id = mk.kode AND k.status IN ('DIAJUKAN', 'DISETUJUI')
         ) THEN 'DIAMBIL'
         ELSE 'BELUM'
       END AS status
FROM mahasiswa m
JOIN mata_kuliah mk ON mk.prodi_id = m.prodi_id
LEFT JOIN v_transkrip t ON t.mahasiswa_id = m.id AND t.mk_kode = mk.kode;

-- Tren IPS untuk perwalian: perubahan dibanding semester sebelumnya dengan LAG(),
-- dan IPK berjalan (rata-rata tertimbang SKS sampai semester itu) dengan SUM() OVER.
-- Catatan: IPK berjalan menghitung semua pengambilan; IPK resmi (fn_ipk) memakai nilai terbaik
-- bila mata kuliah diulang, jadi keduanya bisa sedikit berbeda untuk mahasiswa yang mengulang.
CREATE OR REPLACE VIEW v_tren_ips AS
SELECT mahasiswa_id,
       semester_kode,
       tahun_ajaran,
       jenis,
       sks_diambil,
       ips,
       LAG(ips) OVER w AS ips_sebelumnya,
       ROUND(ips - LAG(ips) OVER w, 2) AS perubahan,
       ROUND(SUM(ips * sks_diambil) OVER w / SUM(sks_diambil) OVER w, 2) AS ipk_berjalan,
       ROW_NUMBER() OVER w AS semester_ke
FROM v_ips_semester
WINDOW w AS (PARTITION BY mahasiswa_id ORDER BY semester_kode);

-- Mahasiswa berisiko per kelas: gabungan kehadiran dan nilai komponen yang sudah masuk.
-- Poin: kehadiran KRITIS 2 / WASPADA 1, ETS di bawah batas 2, rata-rata kuis di bawah batas 1.
-- (Kriteria tugas belum dikumpulkan ditambahkan saat modul Tugas dibangun di tahap 2.)
CREATE OR REPLACE VIEW v_mahasiswa_berisiko AS
SELECT y.*,
       (CASE y.tingkat_hadir WHEN 'KRITIS' THEN 2 WHEN 'WASPADA' THEN 1 ELSE 0 END)
       + IF(y.nilai_ets IS NOT NULL AND y.nilai_ets < y.batas_nilai, 2, 0)
       + IF(y.nilai_kuis IS NOT NULL AND y.nilai_kuis < y.batas_nilai, 1, 0) AS poin
FROM (
  SELECT ph.kelas_id,
         ph.mahasiswa_id,
         ph.semester_id,
         pk.npm,
         pk.nama,
         ph.persen_hadir,
         ph.tingkat AS tingkat_hadir,
         ets.nilai AS nilai_ets,
         kuis.nilai AS nilai_kuis,
         COALESCE(fn_pengaturan_int('batas_nilai_risiko'), 55) AS batas_nilai
  FROM v_peringatan_hadir ph
  JOIN v_peserta_kelas pk ON pk.kelas_id = ph.kelas_id AND pk.mahasiswa_id = ph.mahasiswa_id
  LEFT JOIN nilai_komponen ets ON ets.krs_detail_id = pk.krs_detail_id AND ets.komponen = 'ETS'
  LEFT JOIN nilai_komponen kuis ON kuis.krs_detail_id = pk.krs_detail_id AND kuis.komponen = 'KUIS'
) y;

-- Selesai. Cek: SHOW TABLES; SHOW TRIGGERS; SHOW FUNCTION STATUS WHERE Db = 'siakad_desain';

-- =====================================================================
-- 10. TUGAS TAHAP 2: tugas, pengumpulan, pengingat (proposal 3.3.3 no. 13-15)
--     Tabel dari apps/akademik/models.py (migration akademik 0002_tugas),
--     objek dari sql/mysql/08_tugas.sql (migration dbobjects 0004_objek_tugas).
--     Nama proposal -> tabel: tugas_kuliah -> tugas, pengumpulan_tugas -> pengumpulan_tugas,
--     notifikasi_tugas -> notifikasi_tugas (+ notifikasi untuk lonceng, antrean_email untuk email).
-- =====================================================================

CREATE TABLE tugas (
  id                BIGINT       NOT NULL AUTO_INCREMENT,
  kelas_id          BIGINT       NOT NULL,
  judul             VARCHAR(150) NOT NULL,
  deskripsi         LONGTEXT     NOT NULL,
  lampiran          VARCHAR(255) NOT NULL DEFAULT '' COMMENT 'path di media/tugas/<kelas_id>/soal/',
  tenggat           DATETIME(6)  NOT NULL COMMENT 'UTC; tampil sebagai WIB',
  terima_terlambat  BOOL         NOT NULL DEFAULT 0,
  dibuat_oleh_id    BIGINT       NULL,
  dibuat_at         DATETIME(6)  NOT NULL,
  PRIMARY KEY (id),
  KEY ix_tugas_kelas_tenggat (kelas_id, tenggat),
  CONSTRAINT fk_tugas_kelas FOREIGN KEY (kelas_id) REFERENCES kelas (id) ON DELETE CASCADE,
  CONSTRAINT fk_tugas_dosen FOREIGN KEY (dibuat_oleh_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

CREATE TABLE pengumpulan_tugas (
  id               BIGINT        NOT NULL AUTO_INCREMENT,
  tugas_id         BIGINT        NOT NULL,
  mahasiswa_id     BIGINT        NOT NULL,
  file             VARCHAR(255)  NOT NULL COMMENT 'path di media/tugas/<kelas_id>/<tugas_id>/',
  catatan          LONGTEXT      NOT NULL,
  dikumpulkan_at   DATETIME(6)   NOT NULL COMMENT 'diisi trigger dengan UTC_TIMESTAMP',
  terlambat        BOOL          NOT NULL DEFAULT 0 COMMENT 'dihitung trigger',
  nilai            DECIMAL(5,2)  NULL,
  dinilai_oleh_id  BIGINT        NULL,
  dinilai_at       DATETIME(6)   NULL COMMENT 'diisi trigger',
  PRIMARY KEY (id),
  UNIQUE KEY uq_pengumpulan (tugas_id, mahasiswa_id),
  CONSTRAINT ck_pengumpulan_nilai CHECK (nilai IS NULL OR (nilai >= 0 AND nilai <= 100)),
  CONSTRAINT fk_pengumpulan_tugas FOREIGN KEY (tugas_id) REFERENCES tugas (id) ON DELETE CASCADE,
  CONSTRAINT fk_pengumpulan_mhs FOREIGN KEY (mahasiswa_id) REFERENCES mahasiswa (id) ON DELETE CASCADE,
  CONSTRAINT fk_pengumpulan_dosen FOREIGN KEY (dinilai_oleh_id) REFERENCES dosen (id)
) ENGINE=InnoDB;

CREATE TABLE aturan_pengingat (
  kode         VARCHAR(10)       NOT NULL COMMENT 'H-7, H-3, H-1, J-3',
  label        VARCHAR(60)       NOT NULL,
  jam_sebelum  SMALLINT UNSIGNED NOT NULL,
  aktif        BOOL              NOT NULL DEFAULT 1,
  PRIMARY KEY (kode),
  CONSTRAINT ck_aturan_jam CHECK (jam_sebelum > 0)
) ENGINE=InnoDB;

-- Satu baris per pemicu per mahasiswa per tugas. UNIQUE = pengingat tidak pernah terkirim dua kali.
CREATE TABLE notifikasi_tugas (
  id             BIGINT       NOT NULL AUTO_INCREMENT,
  tugas_id       BIGINT       NOT NULL,
  mahasiswa_id   BIGINT       NOT NULL,
  kode_trigger   VARCHAR(12)  NOT NULL COMMENT 'TUGAS_BARU atau aturan_pengingat.kode',
  notifikasi_id  BIGINT       NULL,
  dibuat_at      DATETIME(6)  NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_notifikasi_tugas (tugas_id, mahasiswa_id, kode_trigger),
  CONSTRAINT fk_nt_tugas FOREIGN KEY (tugas_id) REFERENCES tugas (id) ON DELETE CASCADE,
  CONSTRAINT fk_nt_mhs FOREIGN KEY (mahasiswa_id) REFERENCES mahasiswa (id) ON DELETE CASCADE,
  CONSTRAINT fk_nt_notifikasi FOREIGN KEY (notifikasi_id) REFERENCES notifikasi (id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- Objek SQL (salinan sql/mysql/08_tugas.sql; butuh event_scheduler = ON untuk pengingat otomatis)

DELIMITER $$

INSERT IGNORE INTO aturan_pengingat (kode, label, jam_sebelum, aktif) VALUES
  ('H-7', '7 hari sebelum tenggat', 168, 1),
  ('H-3', '3 hari sebelum tenggat', 72, 1),
  ('H-1', '24 jam sebelum tenggat', 24, 1),
  ('J-3', '3 jam sebelum tenggat', 3, 1)
$$

INSERT IGNORE INTO pengaturan_akademik (kunci, nilai, keterangan) VALUES
  ('url_situs', 'http://127.0.0.1:8000', 'Alamat SIAKAD untuk tautan di email notifikasi')
$$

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
$$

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
$$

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
$$

CREATE EVENT ev_pengingat_tugas
ON SCHEDULE EVERY 15 MINUTE
ON COMPLETION PRESERVE
ENABLE
COMMENT 'Pengingat tugas H-7, H-3, H-1 (24 jam), J-3 ke lonceng dan antrean email'
DO CALL sp_kirim_pengingat_tugas()
$$

CREATE TRIGGER trg_tugas_ai
AFTER INSERT ON tugas
FOR EACH ROW
BEGIN
  IF COALESCE(@siakad_seed, 0) = 0 AND NEW.tenggat > UTC_TIMESTAMP(6) THEN
    CALL sp_notifikasi_tugas(NEW.id, 'TUGAS_BARU');
  END IF;
END
$$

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
$$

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
$$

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
$$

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
$$

CREATE OR REPLACE VIEW v_mahasiswa_berisiko AS
SELECT y.*,
       (CASE y.tingkat_hadir WHEN 'KRITIS' THEN 2 WHEN 'WASPADA' THEN 1 ELSE 0 END)
       + IF(y.nilai_ets IS NOT NULL AND y.nilai_ets < y.batas_nilai, 2, 0)
       + IF(y.nilai_kuis IS NOT NULL AND y.nilai_kuis < y.batas_nilai, 1, 0)
       + IF(y.tugas_terlewat > 0, 1, 0) AS poin
FROM (
  SELECT ph.kelas_id,
         ph.mahasiswa_id,
         ph.semester_id,
         pk.npm,
         pk.nama,
         ph.persen_hadir,
         ph.tingkat AS tingkat_hadir,
         ets.nilai AS nilai_ets,
         kuis.nilai AS nilai_kuis,
         COALESCE(fn_pengaturan_int('batas_nilai_risiko'), 55) AS batas_nilai,
         (SELECT COUNT(*)
          FROM tugas t
          WHERE t.kelas_id = ph.kelas_id AND t.tenggat <= UTC_TIMESTAMP(6)
            AND NOT EXISTS (SELECT 1 FROM pengumpulan_tugas pg
                            WHERE pg.tugas_id = t.id AND pg.mahasiswa_id = ph.mahasiswa_id)) AS tugas_terlewat
  FROM v_peringatan_hadir ph
  JOIN v_peserta_kelas pk ON pk.kelas_id = ph.kelas_id AND pk.mahasiswa_id = ph.mahasiswa_id
  LEFT JOIN nilai_komponen ets ON ets.krs_detail_id = pk.krs_detail_id AND ets.komponen = 'ETS'
  LEFT JOIN nilai_komponen kuis ON kuis.krs_detail_id = pk.krs_detail_id AND kuis.komponen = 'KUIS'
) y
$$

DELIMITER ;

-- =====================================================================
-- 11. KRS, KHS, UKT TAHAP 3-5 (salinan sql/mysql/09_krs.sql, migration dbobjects 0005_objek_krs)
--     Tidak ada tabel baru. Aturan KRS (BR-03, BR-04, bentrok, prasyarat, kuota) ditegakkan
--     sp_ajukan_krs dalam transaksi aplikasi; status KRS dijaga trg_krs_bu dan diaudit trg_krs_au.
-- =====================================================================

DELIMITER $$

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
$$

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
$$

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
$$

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
$$

CREATE OR REPLACE VIEW v_khs_semester AS
SELECT t.*,
       CASE
         WHEN t.perubahan IS NULL THEN 'AWAL'
         WHEN t.perubahan >= 0.10 THEN 'NAIK'
         WHEN t.perubahan <= -0.10 THEN 'TURUN'
         ELSE 'STABIL'
       END AS label_tren
FROM v_tren_ips t
$$

CREATE OR REPLACE VIEW v_mk_bermasalah AS
SELECT t.mahasiswa_id, t.mk_kode, t.mk_nama, t.sks, t.huruf, t.lulus, t.semester_kode
FROM v_transkrip t
WHERE t.huruf IN ('D', 'E')
$$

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
$$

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
$$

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
$$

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
$$

DELIMITER ;
