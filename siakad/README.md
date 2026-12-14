# SIAKAD Sains Data UPN Veteran Jawa Timur

Sistem informasi akademik Prodi Sains Data yang menggabungkan **ilmu2** (LMS, menjadi modul *Akademik*)
dan **SIAMIK** (menjadi modul *Administrasi*). Tugas mata kuliah Basis Data Lanjut.

Stack: **Python 3.14 (3.13 juga bisa) · Django 5.2 LTS · MySQL 8.0.19+ (disarankan 8.4 LTS)** · HTML + CSS tanpa build step.

> Tetap di Django 5.2. Django 6.x tidak mendukung MySQL 8.0.

---

## 1. Yang perlu disiapkan

| Software | Versi | Untuk apa | Unduh |
| --- | --- | --- | --- |
| Python | 3.14 atau 3.13 | Menjalankan Django | python.org, centang *Add python.exe to PATH* saat instal |
| MySQL Server + MySQL Workbench | 8.4 LTS (8.0.19+ juga bisa) | Database | dev.mysql.com, pilih *MySQL Installer for Windows* (sudah termasuk Workbench) |
| Mailpit | terbaru | Menangkap email OTP di laptop | github.com/axllent/mailpit/releases, file `mailpit-windows-amd64.zip` |
| Git | terbaru | Kolaborasi lewat GitHub | git-scm.com |
| VS Code | terbaru (opsional) | Editor kode | code.visualstudio.com |
| Figma | akun gratis | Desain UI/UX | figma.com |
| Browser | Chrome / Edge | Membuka web | – |

Catat **password root MySQL** saat instalasi, karena akan dipakai di file `.env`.

---

## 2. Database: apa yang harus dibuat?

**Cukup buat satu database kosong bernama `siakad`.** Tabel tidak perlu dibuat manual.
Perintah `python manage.py migrate` otomatis membuat:

- **34 tabel aplikasi + 18 view** dalam 8 kelompok: Referensi, Orang, Kurikulum, Akun, KRS & Nilai, Keuangan, Komunikasi, Akademik (LMS)
- **3 peran**: Superadmin (pengelola web: tugas admin akademik + keuangan), Dosen, Mahasiswa
- **5 function, 5 view, 2 procedure, 10 trigger**, 2 generated column, dan 1 CHECK tambahan (dari folder `sql/mysql/`)
- Tabel bawaan Django (`auth_group`, `django_session`, dan lainnya)

| Database | Dibuat oleh | Dipakai untuk |
| --- | --- | --- |
| `siakad` | Kamu (kosong), lalu diisi `migrate` + `seed_data` | Web yang dijalankan |
| `siakad_desain` (opsional) | Script `docs/siakad_schema.sql` | ERD, laporan, latihan query. Isinya sama persis dengan `siakad` |

> Jangan jalankan `docs/siakad_schema.sql` ke database `siakad`. Kalau tabelnya sudah ada,
> `migrate` akan gagal dengan error *Table already exists*.

ERD: buka dbdiagram.io lalu tempel isi `docs/siakad_erd.dbml`, atau di MySQL Workbench pilih
*Database → Reverse Engineer* → `siakad_desain`.

---

## 3. Langkah menjalankan di laptop (Windows, PowerShell)

Jalankan **satu per satu** dari folder `siakad`.

### 3.1 Virtual environment dan paket
```powershell
python --version                 # pastikan 3.14.x atau 3.13.x
python -m venv .venv
.venv\Scripts\Activate.ps1       # berhasil jika muncul (.venv) di awal baris
pip install -r requirements.txt
```
- Muncul *"running scripts is disabled"*: jalankan `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, lalu aktivasi lagi.
- Driver MySQL yang dipakai sekarang adalah **PyMySQL** (sudah ada di `requirements.txt`), jadi tidak perlu compiler/header MySQL. `mysqlclient` tidak lagi diwajibkan — ini yang membuat build Vercel tidak gagal.
- `DLL load failed while importing _mysql: An Application Control policy has blocked this file`: hanya muncul jika kamu memasang `mysqlclient` secara manual di Windows. PyMySQL tidak memakai DLL, jadi tidak terkena masalah ini. Jangan mematikan Smart App Control.

### 3.2 Buat database (MySQL Workbench atau MySQL Command Line Client, login sebagai root)
```sql
CREATE DATABASE siakad CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
SET GLOBAL log_bin_trust_function_creators = 1;
```
Baris kedua mengizinkan MySQL membuat function dan trigger. Tanpa baris ini akan muncul error 1418.
Setelah MySQL di-restart, baris ini perlu dijalankan lagi (hanya saat `migrate`).

### 3.3 File konfigurasi
```powershell
copy .env.example .env
notepad .env
```
- Isi `DB_PASSWORD=` dengan password root MySQL.
- Belum memasang Mailpit? Hapus `#` di depan baris `EMAIL_BACKEND=...console...`, sehingga kode OTP (fitur Lupa password) tampil di terminal.

### 3.4 Buat tabel dan isi data contoh
```powershell
python manage.py makemigrations
python manage.py migrate
python manage.py seed_data
```
Di akhir `seed_data` muncul daftar **akun demo** (NPM/NIP), lalu file `akun_password.csv` dibuat berisi password awal **semua** akun (lihat bagian 4).

### 3.5 Jalankan
```powershell
python manage.py runserver
```
Buka **http://127.0.0.1:8000**. Jika memakai Mailpit, jalankan `mailpit.exe` di jendela lain, lalu buka inbox-nya di **http://localhost:8025**.

### 3.6 Lain kali
```powershell
.venv\Scripts\Activate.ps1
python manage.py runserver
```

### 3.7 Setelah menarik update (ada model atau objek SQL baru)
```powershell
python manage.py makemigrations     # hanya Programmer 1; anggota lain cukup migrate
python manage.py migrate
```
Kalau MySQL/Laragon sempat di-restart, jalankan lagi `SET GLOBAL log_bin_trust_function_creators = 1;` di phpMyAdmin sebelum `migrate` (pengaturan ini hilang setiap restart).

Update **Akademik tahap 1** (materi + presensi) dan **tahap 5** (peringatan kehadiran, progres studi, tren IPS) menambah data contoh lewat perintah terpisah, jadi database lama tidak perlu dikosongkan:
```powershell
python manage.py seed_akademik
```
Perintah ini mengisi pertemuan, presensi, materi, nilai ETS semester aktif, tugas beserta pengumpulannya, dan dua kunci pengaturan baru (`sks_lulus`, `ambang_waspada_hadir_persen`). Bila data akademik sudah ada, pakai `python manage.py seed_akademik --hapus`.

**Tugas dan pengingat (tahap 2)** memakai MySQL event scheduler. Supaya permanen, tambahkan dua baris ini di `my.ini` (Laragon: menu MySQL → my.ini) di bawah `[mysqld]`, lalu Stop/Start All:
```ini
event_scheduler=ON
log_bin_trust_function_creators=1
```
Cek di phpMyAdmin: `SHOW VARIABLES LIKE 'event_scheduler';` harus `ON`. Email masuk antrean dan dikirim oleh `python manage.py kirim_email` (ke Mailpit, bukan email sungguhan). Tanpa event scheduler, pengingat bisa dijalankan manual: `python manage.py pengingat_tugas --kirim`.

**KRS, KHS, dan UKT (tahap 3-5)** butuh semester berikutnya (Genap 2026/2027) dengan periode KRS terbuka. Untuk database lama:
```powershell
python manage.py seed_krs          # sekali; isi ulang: python manage.py seed_krs --hapus
```
Perintah ini membuat semester Genap 2026/2027 (periode KRS dibuka 14 hari), kelas paket 2 dan 4, tagihan UKT semester itu (pelunasan oleh trigger), dan beberapa KRS bimbingan dosen wali demo yang diajukan lewat `sp_ajukan_krs`. `seed_data` pada database baru sudah menjalankannya otomatis.

---

### 3.8 Pembaruan 3 peran (Superadmin, Dosen, Mahasiswa) – 34 tabel
Enam tabel dihapus: `staf`, `jabatan_dosen`, `riwayat_status_mahasiswa`, `grup_kelas` (pindah ke kolom `kelas.grup_*`),
`cicilan_ukt`, `pengajuan_keringanan`. Kaprodi kini `prodi.kaprodi_id`; pembayaran dicatat Superadmin.
```powershell
python manage.py makemigrations --check --dry-run   # harus "No changes detected"
python manage.py migrate                            # akun 0004, keuangan 0002, master 0004, akademik 0004, dbobjects 0006
python manage.py seed_data --hapus                  # data dosen & mahasiswa tetap sama (seed deterministik)
```
Jika `migrate` gagal membuat function (error 1419), jalankan lagi `SET GLOBAL log_bin_trust_function_creators = 1;` di phpMyAdmin.
File `templates/core/home_staf.html` tidak dipakai lagi dan boleh dihapus.

### 3.9 Pembaruan nilai 3 komponen, tanpa Kuis / Forum / Mahasiswa berisiko
Nilai akhir = **Tugas 30% + ETS 35% + EAS 35%** (Kuis dihapus). Tab Kuis dan Forum (grup WhatsApp, kolom `kelas.grup_*`),
fitur Mahasiswa berisiko (`v_mahasiswa_berisiko`), dan menu Administrasi > Ujian dihapus. Lampiran pengumuman kini selalu terunduh.
```powershell
python manage.py makemigrations --check --dry-run   # harus "No changes detected"
python manage.py migrate                            # administrasi 0002, master 0005, notifikasi 0002, dbobjects 0007
python manage.py seed_data --hapus                  # opsional; data dosen & mahasiswa tetap sama, nilai/IPK memakai bobot baru
```
`dbobjects.0007` juga menghitung ulang nilai akhir yang sudah ada dengan bobot baru (nilai terkunci ikut), jadi IPK berubah.

## 4. Akun demo

Password semua akun demo: `SiakadDemo#2026`. NPM/NIP-nya dicetak di akhir `seed_data`. Hanya ada **3 peran**: Superadmin, Dosen, Mahasiswa.

Isi data contoh: 154 dosen dari `apps/core/data/dosen.csv` (nama sintetis dataset kelompok; NIP dibuat seed dengan digit jenis kelamin yang sesuai, 12 di antaranya dosen wali), angkatan 2024 dan 2026 masing-masing 40 mahasiswa, dan angkatan 2025 sebanyak 153 mahasiswa (NPM 25083010001-153, proporsi 66 L / 87 P seperti angkatan asli). Parameter penilaian (tabel `skala_nilai`): A 85–100, A- 80–84,99, B+ 75–79,99, B 70–74,99, B- 65–69,99, C+ 60–64,99, C 55–59,99, D 50–54,99, E 0–49,99 (tidak lulus); tampil di Hasil Studi, halaman penilaian tugas dosen, dan cetakan KHS/transkrip. Kurikulum mengikuti **Kurikulum MBKM Sains Data UPN "Veteran" Jawa Timur (10-2022)**: 52 mata kuliah, 144 SKS, prasyarat sesuai dokumen; semester V-VII memakai paket saran dari MK wajib tambahan dan MK pilihan. **Semua nama mahasiswa dibuat acak oleh Faker**, kecuali akun demo `25083010118` (Farel Ilfi Rohman, dipakai atas permintaan pemilik nama): nilai, IPK, dan status UKT di database ini fiktif, jadi sengaja tidak ditempelkan ke nama orang sungguhan.

| Peran | Bisa mencoba |
| --- | --- |
| Mahasiswa (Farel, `25083010118`) | Home, Akademik (materi, presensi, tugas), Administrasi: isi KRS Genap, Hasil Studi (KHS + transkrip cetak), Keuangan (UKT + bukti registrasi) |
| Dosen (wali Farel + pengampu) | Buka/ubah kelas sendiri, presensi, materi, tugas, nilai; Perwalian: setujui/revisi KRS, tren IPS, MK bermasalah, status UKT |
| `superadmin` | Home pengelola: buka/tutup periode KRS, catat pembayaran UKT (trigger melunasi), pintasan ke data master, pengumuman, akun (reset password, buka kunci), audit log; panel admin `/admin` |

Kaprodi (dosen pertama di `dosen.csv`) tercatat di `prodi.kaprodi_id` dan login dengan password awalnya sendiri.

**Tidak ada aktivasi akun.** Setiap NPM/NIP langsung bisa masuk dengan password awalnya sendiri (format `xxxx-xxxx`).
Password awal tidak disimpan sebagai teks di database; perintah berikut menghitungnya ulang dari `SECRET_KEY` + NPM/NIP:
```powershell
python manage.py password_akun                  # tulis akun_password.csv (semua akun; buka dengan Excel)
python manage.py password_akun 25083010122      # lihat password satu akun di terminal
```
- `akun_password.csv` berisi password teks biasa: sudah masuk `.gitignore`, jangan di-commit atau dibagikan di grup.
- Password yang diganti pemiliknya lewat *Lupa password* tercatat "sudah diganti pemilik akun" (tidak bisa dilihat lagi).
- Mahasiswa berstatus selain AKTIF (cuti, lulus, DO) dan dosen nonaktif tidak bisa masuk.
- Jangan mengganti `SECRET_KEY` di `.env` setelah password dibagikan. Jika terpaksa, jalankan `python manage.py password_akun --ulang`.

**Database lama (sebelum pembaruan ini):** jalankan `python manage.py migrate` lalu `python manage.py password_akun`.
Migration `akun.0003_tanpa_aktivasi` menandai akun demo dengan grup *Akun Demo* (penanda untuk seed, bukan hak akses);
`password_akun` mengaktifkan semua akun lain dengan password awalnya.

---

## 5. Peta folder

```
siakad/
├── manage.py                     perintah Django
├── requirements.txt              daftar paket Python
├── .env.example                  contoh konfigurasi (salin jadi .env, JANGAN commit .env)
├── config/
│   ├── settings.py               pengaturan (database, email, aturan login)
│   └── urls.py                   pintu URL utama
├── apps/                         KODE PROGRAM (satu folder = satu modul)
│   ├── core/                     Home, audit log, middleware, seed_data, kirim_email, filter warna_mk
│   ├── master/                   prodi, semester, skala nilai, UKT, mahasiswa, dosen, kurikulum, kelas
│   ├── akun/                     akun, password awal, OTP lupa password, login + kunci 15 menit
│   ├── pengumuman/               Master Room
│   ├── administrasi/             KRS, bobot & nilai komponen, nilai akhir, dashboard
│   ├── keuangan/                 tagihan UKT, pembayaran
│   ├── notifikasi/               notifikasi, antrean email
│   ├── akademik/                 LMS: topik, materi, pertemuan, presensi, tugas
│   └── dbobjects/                memasang file sql/mysql saat migrate
├── sql/mysql/                    OBJEK DATABASE LANJUT (function, view, procedure, trigger)
├── templates/                    TAMPILAN HTML (lihat bagian 6)
├── static/
│   ├── css/siakad.css            SATU-SATUNYA file gaya (warna, huruf, komponen)
│   └── img/logo-sains-data.svg   logo + favicon
└── docs/
    ├── prototipe/index.html      prototipe interaktif yang sudah disetujui (buka langsung di browser)
    ├── siakad_schema.sql         DDL lengkap (database siakad_desain)
    └── siakad_erd.dbml           ERD untuk dbdiagram.io
```

### Siapa mengerjakan file apa

| Peran | Folder/file utama | Jangan diubah tanpa koordinasi |
| --- | --- | --- |
| Programmer 1 (database) | `apps/*/models.py`, `sql/mysql/*.sql`, `apps/core/management/commands/seed_data.py` | `apps/*/migrations/` (hanya Programmer 1 yang menjalankan `makemigrations`) |
| Programmer 2 (aplikasi) | `apps/*/views.py`, `apps/*/urls.py`, `apps/*/forms.py`, `templates/**` | `config/settings.py` |
| UI/UX 1 & 2 | `static/css/siakad.css`, `templates/**`, `templates/partials/**`, file Figma | `apps/**` (Python) |
| Sistem Analis 1 & 2 | `docs/` (ERD, kamus data, use case), menguji `sql/mysql/` dengan query demo | – |
| Penulis Laporan | `docs/` (screenshot, laporan), dokumen perancangan | – |
| Project Manager | README, board tugas GitHub Projects | – |

---

## 6. Panduan UI/UX

### 6.1 Sumber desain
1. **`docs/prototipe/index.html`**: acuan tampilan yang sudah disetujui. Buka dengan klik dua kali (tidak butuh server). Di sana semua halaman, termasuk yang belum dikoding, sudah bisa dicoba.
2. **`static/css/siakad.css`**: penerapan desain di web asli. Warna diatur **hanya** di blok `:root` (bagian 1. token).
3. **`templates/partials/`**: potongan tampilan yang dipakai ulang.

### 6.2 Identitas visual (sumber: Figma Frame 1-4; jangan diubah tanpa kesepakatan tim)

| Elemen | Nilai |
| --- | --- |
| Warna dominan | tosca `#1aa898` (topbar, banner, tombol utama, pintu Akademik) |
| Teks tautan | tosca tua `#0d8375` (tosca `#1aa898` terlalu pucat untuk teks kecil di atas putih) |
| Aksen | kuning `#f2bc1e` (menu aktif, tombol Masuk/Keluar, pintu Administrasi, logo) |
| Latar | `#f1f7f7`, kartu putih `#ffffff`, isian form abu-abu `#dcdcdc` |
| Huruf | Plus Jakarta Sans (judul), Inter (teks); teks utama hampir hitam `#121a19` |
| Motif banner | `jaringan` (Home, halaman masuk), `sebar` (Akademik), `batang` (Administrasi), `kurva` (Pengumuman) |
| Logo topbar | logo resmi prodi di kotak putih: taruh file di `static/img/logo-prodi.png` (persegi, min. 256×256 px). Selama file belum ada, dipakai logo Sains Data |
| Logo panel masuk | grafik batang + garis tren di kotak kuning: `templates/partials/logo.svg` |
| Gerak | perpindahan halaman memudar, konten muncul berurutan, kartu terangkat saat disorot; dimatikan otomatis bila pengguna memilih "kurangi animasi" |
| Pop-up | pesan sistem = toast kanan atas (HP: bawah), konfirmasi hapus = dialog `<form data-konfirmasi="...">` |

### 6.3 Halaman → file template → URL

| Halaman | URL | Template |
| --- | --- | --- |
| Master Room (publik) | `/` | `templates/pengumuman/master_room.html` |
| Detail pengumuman | `/pengumuman/<id>/` | `templates/pengumuman/detail.html` |
| Masuk | `/akun/masuk/` | `templates/akun/masuk.html` |
| Lupa password, langkah 1 | `/akun/lupa-password/` | `templates/akun/mulai.html` |
| Lupa password, langkah 2 | `/akun/lupa-password/verifikasi/` | `templates/akun/verifikasi.html` |
| Home mahasiswa / dosen / superadmin | `/home/` | `templates/core/home_mahasiswa.html`, `home_dosen.html`, `home_superadmin.html` |
| Beranda Akademik | `/akademik/` | `templates/akademik/beranda.html` |
| Dosen membuka / mengubah / menghapus kelas | `/akademik/kelas/buat/`, `/akademik/kelas/<id>/ubah/` | `templates/akademik/kelas_form.html` (dosen pembuat otomatis jadi koordinator; semester aktif atau semester KRS berikutnya; cek bentrok jadwal dosen dan ruang; hapus hanya bila belum ada peserta KRS) |
| Halaman kelas (mahasiswa dan dosen) | `/akademik/kelas/<id>/<tab>/` | `templates/akademik/kelas.html` + `_tab_materi.html`, `_tab_presensi_dosen.html`, `_tab_presensi_mahasiswa.html`, `_tab_peserta.html`, `_tab_segera.html` |
| Rekap presensi + peringatan + line chart kehadiran | `/administrasi/presensi/?kelas=<id>` | `templates/administrasi/presensi.html`, `partials/peringatan_hadir.html` |
| Progres studi (mahasiswa) | `/administrasi/progres/` | `templates/administrasi/progres.html` |
| Perwalian + tren IPS (dosen wali) | `/administrasi/perwalian/` | `templates/administrasi/perwalian.html` |
| Tab Tugas (dosen / mahasiswa) | `/akademik/kelas/<id>/tugas/` | `templates/akademik/_tab_tugas_dosen.html`, `_tab_tugas_mahasiswa.html` |
| Detail tugas: kumpul, nilai, unduh | `/akademik/tugas/<id>/` (tautan ini juga dipakai notifikasi dan email) | `templates/akademik/tugas_detail.html` |
| Deadline Tracker (Home dan Beranda Akademik) | – | `templates/partials/deadline_tracker.html` |
| Notifikasi (lonceng) | `/notifikasi/` | `templates/notifikasi/daftar.html` |
| Cetak riwayat IPK + grafik (zona aman IPK 3,00) | `/administrasi/hasil-studi/ipk/cetak/` | `templates/administrasi/cetak_ipk.html` |
| Cetak KHS satu semester / rekap nilai tugas satu semester | `/administrasi/hasil-studi/<kode>/khs/cetak/`, `.../<kode>/tugas/cetak/` | `templates/administrasi/cetak_khs.html`, `cetak_tugas.html` |
| Dashboard Administrasi | `/administrasi/` | `templates/administrasi/dashboard.html` |
| KRS: isi, tarik pengajuan, KRS semester aktif | `/administrasi/krs/` (tautan notifikasi KRS) | `templates/administrasi/krs.html`, `_tabel_krs.html` |
| Cetak KRS (A4 / PDF) | `/administrasi/krs/<id>/cetak/` | `templates/administrasi/cetak_krs.html` (kerangka cetak: `_cetak_dasar.html`) |
| Hasil Studi: KHS per semester + label tren | `/administrasi/hasil-studi/` | `templates/administrasi/hasil_studi.html` |
| Cetak transkrip | `/administrasi/hasil-studi/transkrip/` | `templates/administrasi/cetak_transkrip.html` |
| Keuangan: tagihan UKT, riwayat bayar | `/administrasi/keuangan/` | `templates/administrasi/keuangan.html` |
| Cetak bukti registrasi (UKT lunas + KRS disetujui) | `/administrasi/keuangan/<tagihan_id>/bukti/` | `templates/administrasi/cetak_bukti.html` |
| Periksa KRS bimbingan (dosen wali) | `/administrasi/perwalian/krs/<id>/` (tautan notifikasi dosen) | `templates/administrasi/perwalian_krs.html` |
| Pengumuman + unduh lampiran (selalu terunduh, tidak dibuka di tab) | `/pengumuman/<id>/`, `/pengumuman/<id>/lampiran/` | `templates/pengumuman/detail.html` |
| Email OTP | – | `templates/email/otp.html`, `otp.txt` |
| Kerangka semua halaman (topbar, bottom nav, dialog konfirmasi) | – | `templates/base.html` + `static/js/siakad.js` |

**Nama file untuk halaman fase berikutnya** (supaya seragam, pakai nama ini saat membuat):

| Modul | Template baru |
| --- | --- |
| Akademik (tab baru di halaman kelas) | `akademik/_tab_nilai.html` (input nilai ETS/EAS) |

**Aset identitas** (`static/img/`): `logo-prodi.png` (logo Program Studi Sains Data, tampil di topbar dan kop cetak), `logo-upn.png` (logo UPN "Veteran" Jawa Timur, di sampingnya), `latar-gedung-upn.jpg` (foto gedung yang sudah diburamkan, dipakai sebagai bayangan latar lewat `body::before` dengan opacity 38%). Halaman masuk/lupa password mencantumkan bahwa ini prototipe proyek mata kuliah, bukan portal resmi universitas.

### 6.4 Potongan yang dipakai ulang (`templates/partials/`)

| File | Isi | Cara pakai |
| --- | --- | --- |
| `logo.svg`, `logo_kecil.svg` | Logo Sains Data | `{% include "partials/logo.svg" %}` |
| `motif/jaringan.svg`, `sebar.svg`, `batang.svg`, `kurva.svg` | Motif banner | `{% include "partials/motif/sebar.svg" %}` di dalam `<section class="hero">` |
| `hero_wm.html` | Watermark "Sains Data · UPN Veteran Jawa Timur" | di akhir setiap `<section class="hero">` |
| `ikon/*.svg` | Ikon garis (home, akad, adm, ipk, ips, ukt, krs, sks, sem, …) | `<span class="ikon ikon--tosca">{% include "partials/ikon/ipk.svg" %}</span>` |
| `login_sisi.html` | Panel hijau di halaman masuk/lupa password | `{% include "partials/login_sisi.html" with sisi_judul="…" sisi_teks="…" %}` |
| `status_ukt.html`, `field.html`, `messages.html` | Lencana UKT, field form, pesan | lihat template yang sudah ada |

Warna kartu mata kuliah: `{% load siakad_tags %}` lalu `style="background:{{ kode|warna_mk }}"`.

### 6.5 Penamaan file Figma dan aset

| Jenis | Nama |
| --- | --- |
| File Figma | `SIAKAD-SD · 00 Design System`, `SIAKAD-SD · 01 Wireframe`, `SIAKAD-SD · 02 UI Final` |
| Page di Figma | `00 Token & Komponen`, `01 Publik`, `02 Mahasiswa – Akademik`, `03 Mahasiswa – Administrasi`, `04 Dosen`, `05 Staf` |
| Frame | `<peran>/<halaman>/<ukuran>`, mis. `MHS/Home/Desktop-1440`, `MHS/Home/Mobile-390`, `DSN/Nilai/Desktop-1440` |
| Komponen | `Kartu/Stat`, `Kartu/MataKuliah`, `Banner/Akademik`, `Tombol/Utama`, `Lencana/MKR` |
| Ekspor aset | huruf kecil dengan tanda hubung: `ikon-ipk.svg`, `motif-sebar.svg`, `logo-sains-data.svg` |
| Screenshot laporan | `<nomor>-<halaman>-<ukuran>.png`, mis. `03-dashboard-administrasi-desktop.png`, simpan di `docs/screenshot/` |

---

## 7. Aturan kerja tim (Git)

1. **`makemigrations` hanya dijalankan Programmer 1**, lalu folder `apps/*/migrations/` di-commit. Anggota lain cukup `git pull` lalu `migrate`.
2. Branch per pekerjaan:
   - `fitur/<modul>-<isi>`, mis. `fitur/akademik-deadline-tracker`
   - `desain/<halaman>`, mis. `desain/home-mahasiswa`
   - `perbaikan/<isi>`, mis. `perbaikan/login-lockout`
3. Gabung ke `main` lewat Pull Request yang direview satu anggota lain.
4. Jangan commit `.env`, `.venv/`, `media/`, atau `__pycache__/` (sudah diatur di `.gitignore`).

---

## 8. Objek SQL lanjut (bahan penilaian Basis Data Lanjut)

Semua ada di `sql/mysql/`, dipasang otomatis oleh `migrate`, dan bisa di-rollback dengan `python manage.py migrate dbobjects zero`.

| Jenis | Nama | Aturan bisnis |
| --- | --- | --- |
| Generated column + UNIQUE | `semester_akademik.aktif_kunci` | Hanya satu semester aktif |
| CHECK | `ck_akun_satu_identitas` | Akun terhubung ke paling banyak satu identitas |
| Function | `fn_pengaturan_int`, `fn_max_sks` | Angka aturan dibaca dari tabel (maks 24 SKS; paket kurikulum MBKM 19-23 SKS) |
| Function | `fn_semester_ke`, `fn_ipk`, `fn_boleh_krs` | Semester ke-, IPK nilai terbaik, syarat KRS |
| View | `v_transkrip`, `v_ips_semester`, `v_distribusi_huruf`, `v_status_registrasi`, `v_ringkasan_mahasiswa` | Dashboard dan laporan |
| Procedure | `sp_hitung_nilai_akhir`, `sp_set_bobot_prodi` | Nilai akhir = Tugas 30% + ETS 35% + EAS 35%; total bobot wajib 100 |
| Trigger | `trg_nilai_bi/bu/au`, `trg_nilai_komponen_bi/bu/ai/au/ad`, `trg_pembayaran_bi/ai` | Konversi huruf, kunci nilai, audit, pelunasan otomatis |
| View | `v_peserta_kelas`, `v_rekap_presensi` (file `06_akademik.sql`) | Peserta = KRS disetujui (BR-08); rekap kehadiran dan kelayakan ujian |
| Function | `fn_persen_hadir`, `fn_layak_ujian` | Kehadiran ≥ 80% dari pertemuan yang sudah berlangsung; izin/sakit dihitung hadir (BR-12) |
| Trigger | `trg_presensi_bi/bu/au` | Presensi hanya untuk peserta kelas, baris tidak bisa dipindah, perubahan status diaudit (BR-11, BR-18) |
| View + window function | `v_peringatan_hadir`, `v_presensi_kumulatif` (file `07_analitik.sql`) | Boleh absen berapa kali lagi; data line chart kehadiran (`SUM() OVER`, `ROW_NUMBER()`) |
| View + CTE rekursif | `v_rantai_prasyarat`, `v_progres_studi` | Rantai prasyarat berantai (`WITH RECURSIVE`); status tiap mata kuliah kurikulum |
| View + window function | `v_tren_ips` | Perubahan IPS (`LAG()`), IPK berjalan (`SUM() OVER`), named `WINDOW` |
| View | `v_tugas_mahasiswa` (file `08_tugas.sql`) | Status tugas per mahasiswa (SELESAI / TERLAMBAT / BELUM / LEWAT) untuk Deadline Tracker |
| Trigger | `trg_tugas_ai`, `trg_pengumpulan_bi/bu/au` | Notifikasi tugas baru; hanya peserta; tolak lewat tenggat; waktu kumpul & status terlambat diisi database; audit perubahan nilai |
| Procedure + cursor | `sp_notifikasi_tugas`, `sp_kirim_pengingat_tugas` | Notifikasi lonceng + antrean email sesuai preferensi; jendela pengingat dengan `LEAD()`; idempoten lewat UNIQUE |
| Event | `ev_pengingat_tugas` (tiap 15 menit) | Pengingat H-7, H-3, 24 jam, dan 3 jam sebelum tenggat bagi yang belum mengumpulkan |
| Procedure | `sp_rekap_nilai_tugas` | Rata-rata nilai tugas → komponen TUGAS (upsert `ON DUPLICATE KEY UPDATE`) |
| Procedure (transaksi + kunci baris) | `sp_ajukan_krs` (file `09_krs.sql`) | Semua aturan KRS dicek ulang di database: periode, status Aktif, UKT (BR-03), maks SKS (BR-04), MK ganda, bentrok jadwal (self-join), prasyarat, kuota dengan `SELECT ... FOR UPDATE`; gagal satu = seluruh pengajuan batal |
| Procedure | `sp_putuskan_krs` | Hanya dosen wali mahasiswa itu, hanya KRS Diajukan, revisi wajib bercatatan; notifikasi ke mahasiswa |
| Trigger | `trg_krs_bu`, `trg_krs_au` | Status KRS hanya berpindah sesuai alur (Draf/Revisi → Diajukan → Disetujui/Revisi); setiap perpindahan diaudit |
| Function | `fn_prasyarat_lulus`, `fn_prasyarat_terpenuhi` | Prasyarat lulus dengan huruf minimal (nilai terbaik) |
| View | `v_kuota_kelas`, `v_khs`, `v_khs_semester`, `v_mk_bermasalah` | Kursi terpakai; KHS per semester; label tren Naik/Stabil/Turun (ambang 0,10); MK dengan nilai terbaik D/E untuk perwalian |

### Query demo untuk presentasi
```sql
SELECT * FROM v_ringkasan_mahasiswa ORDER BY ipk DESC LIMIT 5;
CALL sp_set_bobot_prodi(1, 30, 35, 30);                           -- ditolak: total harus 100
UPDATE nilai SET nilai_angka = 99 WHERE dikunci = 1 LIMIT 1;      -- ditolak: nilai terkunci
SELECT id, nominal, status FROM tagihan_ukt WHERE status = 'BELUM' LIMIT 1;
INSERT INTO pembayaran (tagihan_id, bank, no_referensi, jumlah, dibayar_at, dibuat_at)
VALUES (<id>, 'BNI', 'DEMO-001', <nominal>, UTC_TIMESTAMP(), UTC_TIMESTAMP());
SELECT status, lunas_at FROM tagihan_ukt WHERE id = <id>;          -- otomatis LUNAS
UPDATE semester_akademik SET is_aktif = 1 WHERE kode = '20252';   -- ditolak: hanya satu semester aktif
SHOW TRIGGERS; SHOW FUNCTION STATUS WHERE Db = 'siakad'; SHOW PROCEDURE STATUS WHERE Db = 'siakad';

-- Akademik tahap 1: presensi
SELECT m.npm, m.nama, mk.nama AS mata_kuliah, r.hadir, r.izin, r.sakit, r.alpa, r.persen_hadir, r.layak_ujian
FROM v_rekap_presensi r
JOIN mahasiswa m ON m.id = r.mahasiswa_id
JOIN kelas k ON k.id = r.kelas_id
JOIN mata_kuliah mk ON mk.kode = k.mata_kuliah_id
WHERE r.layak_ujian = 0;                                           -- mahasiswa yang belum boleh daftar ujian
-- Konsistensi: rumus di view dan di function harus sama (hasil harus 0 baris)
SELECT * FROM v_rekap_presensi
WHERE persen_hadir <> fn_persen_hadir(mahasiswa_id, kelas_id) OR layak_ujian <> fn_layak_ujian(mahasiswa_id, kelas_id);
-- Ditolak trigger: mahasiswa yang bukan peserta kelas (ganti <id_pertemuan> dan <id_mahasiswa_lain>)
INSERT INTO presensi (pertemuan_id, mahasiswa_id, status, diubah_at) VALUES (<id_pertemuan>, <id_mahasiswa_lain>, 'H', UTC_TIMESTAMP());
-- Ditolak CHECK: status di luar H/I/S/A, dan pertemuan ke-16
UPDATE presensi SET status = 'X' LIMIT 1;
UPDATE pertemuan SET pertemuan_ke = 16 WHERE pertemuan_ke = 15 LIMIT 1;
-- Audit: ubah satu status presensi lewat halaman dosen, lalu lihat jejaknya
SELECT * FROM audit_log WHERE tabel = 'presensi' ORDER BY waktu DESC LIMIT 5;

-- Tahap 5: analitik
SELECT * FROM v_rantai_prasyarat WHERE mata_kuliah_id = 'SD211124' ORDER BY kedalaman;   -- Deep Learning
SELECT mahasiswa_id, semester_kode, ips, ips_sebelumnya, perubahan, ipk_berjalan FROM v_tren_ips
WHERE perubahan <= -0.30 ORDER BY perubahan;                                            -- IPS turun tajam
SELECT * FROM v_presensi_kumulatif WHERE mahasiswa_id = 1 AND kelas_id = (
  SELECT kelas_id FROM v_peringatan_hadir WHERE mahasiswa_id = 1 ORDER BY persen_hadir LIMIT 1);
EXPLAIN SELECT * FROM v_peringatan_hadir WHERE mahasiswa_id = 1;                        -- bahan analisis performa

-- Tahap 2: tugas dan pengingat
SHOW EVENTS;                                                       -- ev_pengingat_tugas, Status ENABLED
SELECT * FROM aturan_pengingat;
SELECT npm, mk_nama, judul, tenggat, status, sisa_menit
FROM v_tugas_mahasiswa JOIN mahasiswa m ON m.id = mahasiswa_id
WHERE status IN ('BELUM', 'LEWAT') ORDER BY tenggat LIMIT 10;
SELECT kode_trigger, COUNT(*) FROM notifikasi_tugas GROUP BY kode_trigger;
CALL sp_kirim_pengingat_tugas();                                   -- satu putaran event secara manual
-- Ditolak trigger: kumpul tugas yang sudah lewat tenggat dan tidak menerima keterlambatan
INSERT INTO pengumpulan_tugas (tugas_id, mahasiswa_id, file, catatan, catatan_dosen, dikumpulkan_at, terlambat)
SELECT t.id, pk.mahasiswa_id, 'x.pdf', '', '', UTC_TIMESTAMP(), 0
FROM tugas t JOIN v_peserta_kelas pk ON pk.kelas_id = t.kelas_id
WHERE t.tenggat < UTC_TIMESTAMP() AND t.terima_terlambat = 0
  AND NOT EXISTS (SELECT 1 FROM pengumpulan_tugas p WHERE p.tugas_id = t.id AND p.mahasiswa_id = pk.mahasiswa_id)
LIMIT 1;
SELECT * FROM audit_log WHERE tabel = 'pengumpulan_tugas' ORDER BY waktu DESC LIMIT 5;  -- setelah nilai diubah

-- Tahap 3-5: KRS, KHS, UKT
SELECT kelas_id, kuota, terisi, sisa FROM v_kuota_kelas WHERE semester_id = (SELECT id FROM semester_akademik WHERE kode = '20262');
SELECT * FROM v_khs_semester WHERE mahasiswa_id = (SELECT id FROM mahasiswa WHERE npm = '25083010001');
SELECT m.npm, b.mk_nama, b.huruf FROM v_mk_bermasalah b JOIN mahasiswa m ON m.id = b.mahasiswa_id LIMIT 10;
SELECT * FROM audit_log WHERE tabel = 'krs' ORDER BY waktu DESC LIMIT 5;  -- jejak Diajukan → Disetujui / Revisi
-- Ditolak trigger: lompat langsung dari Draf ke Disetujui tanpa lewat dosen wali
UPDATE krs SET status = 'DISETUJUI' WHERE status = 'DRAFT' LIMIT 1;
```

---

## 9. Troubleshooting

| Gejala | Solusi |
| --- | --- |
| `py -3.13` → *No suitable Python runtime found* | Python yang terpasang versi lain. Pakai `python -m venv .venv` |
| Error 1418 atau 1419 saat `migrate` | Jalankan `SET GLOBAL log_bin_trust_function_creators = 1;` sebagai root, lalu `migrate` lagi |
| `Access denied for user 'root'` | `DB_PASSWORD` di `.env` salah |
| `Unknown database 'siakad'` | Langkah 3.2 belum dijalankan |
| `RuntimeError: Tabel belum ada` | Jalankan `makemigrations` dulu, lalu `migrate` |
| `Data akademik sudah ada` saat `seed_akademik` | Pakai `python manage.py seed_akademik --hapus` |
| Error 1146 `v_peringatan_hadir doesn't exist` | Migration `dbobjects.0003_objek_analitik` belum jalan: `python manage.py migrate` |
| Kartu mata kuliah tidak bisa dibuka (404) | Halaman kelas hanya untuk dosen pengampu dan mahasiswa yang KRS-nya **Disetujui**. Mahasiswa dengan KRS masih "Diajukan" memang belum bisa masuk |
| Error sintaks di `AS baru ON DUPLICATE KEY UPDATE` | MySQL lebih lama dari 8.0.19. Perbarui MySQL |
| Notifikasi tugas baru muncul, tetapi pengingat H-3/24 jam tidak pernah datang | `event_scheduler` OFF. Lihat bagian 3.7 (my.ini), atau jalankan `python manage.py pengingat_tugas` |
| Menu KRS: "Jadwal pengisian KRS belum diumumkan" / tidak ada formulir | Jalankan `python manage.py seed_krs`, atau login `superadmin` lalu klik **Buka periode 14 hari** di Home |
| KRS ditolak "UKT semester ini belum lunas" | Memang aturan BR-03. Login `superadmin` → Home → **Catat pembayaran** untuk tagihan itu; trigger melunasi, lalu ajukan lagi |
| Login ditolak "Terlalu banyak percobaan gagal. Perangkat Anda diblokir 15 menit" | IP diblokir 15 menit setelah lebih dari 3 kali gagal. Tunggu, atau hapus barisnya di Admin → Blokir IP |
| `makemigrations` membuat migration baru untuk akademik/akun setelah update tahap 2 | Jangan dipakai: hapus file itu, lalu `migrate`. Migration `0002_tugas`, `0002_blokir_ip`, dan `0003_tanpa_aktivasi` sudah disertakan |
| Lupa password: "Email gagal dikirim" | Mailpit belum berjalan, atau aktifkan backend console di `.env` |
| Login: "Akun tidak aktif (status akademik tidak aktif)" | Status mahasiswa bukan AKTIF atau dosen nonaktif. Ubah di panel admin, lalu `python manage.py password_akun` |
| Password dari `akun_password.csv` ditolak | `SECRET_KEY` di `.env` berubah sejak password dibuat. Jalankan `python manage.py password_akun --ulang` lalu bagikan file yang baru |
| `password_akun`: "Grup 'Akun Demo' belum ada" | Jalankan `python manage.py migrate` dulu |
| `ImproperlyConfigured: EMAIL_HOST=... ditolak` | Disengaja: email hanya boleh ke Mailpit lokal atau console, karena alamat di database memakai domain asli kampus |
| `Database sudah berisi data` saat `seed_data` | Pakai `python manage.py seed_data --hapus` |
| Tampilan berantakan tanpa warna | Pastikan `DJANGO_DEBUG=1` di `.env` (file CSS hanya dilayani otomatis saat debug) |
| Ingin mulai dari nol | `DROP DATABASE siakad;` lalu ulangi langkah 3.2 dan 3.4 |
| Build Vercel gagal: `Failed to build mysqlclient` / `pkg-config --exists mysqlclient` | Sudah diperbaiki: `mysqlclient` dihapus dari `requirements.txt`, diganti `PyMySQL`. Push perubahan lalu redeploy (pakai **Clear cache** bila build masih memakai cache lama) |

---

## 10. Deploy ke Vercel

Vercel mendeteksi `siakad/manage.py` dan `WSGI_APPLICATION` secara otomatis. File konfigurasi
yang diperlukan sudah disiapkan di repo: `vercel.json`, `.python-version`, dan `requirements.txt`.

### 10.1 Yang wajib disiapkan

1. **Database MySQL terkelola** (Vercel tidak menyediakan MySQL). Contoh: Railway, Aiven,
   Supabase, atau server MySQL kampus. Catat host, port, nama database, user, dan password.
2. **Environment Variables** di Vercel → Project → Settings → Environment Variables:

   | Variabel | Contoh / keterangan |
   | --- | --- |
   | `DJANGO_SECRET_KEY` | string acak panjang, **jangan** pakai nilai contoh |
   | `DJANGO_DEBUG` | `0` |
   | `DJANGO_ALLOWED_HOSTS` | `siakad-anda.vercel.app,domain-anda.com` |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://siakad-anda.vercel.app,https://domain-anda.com` |
   | `DATABASE_URL` | `mysql://user:password@host:3306/siakad` (paling praktis) |
   | `DB_SSL` | `1` bila MySQL mewajibkan TLS |
   | `DB_SSL_CA` | path ke file CA certificate bila disediakan penyedia |

   Alternatif `DATABASE_URL`: isi `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
   satu per satu. Jika `DATABASE_URL` diisi, nilainya menimpa `DB_*`.

3. **Migrasi database** dijalankan sekali dari laptop (bukan saat build Vercel), dari folder
   `siakad`:

   ```powershell
   $env:DATABASE_URL = "mysql://user:password@host:3306/siakad"
   python manage.py migrate
   python manage.py seed_data          # opsional: data contoh + akun demo
   ```

   Pastikan MySQL terkelola mengizinkan `CREATE FUNCTION/PROCEDURE/TRIGGER/VIEW` (objek SQL
   di `apps.dbobjects`). Beberapa penyedia membatasi ini; jika perlu, minta fitur tersebut
   diaktifkan atau gunakan MySQL 8.0/8.4 biasa.

### 10.2 Deploy

- Hubungkan repo GitHub ke Vercel. **Root Directory biarkan kosong** (Vercel menemukan
  `siakad/manage.py`). Framework otomatis terdeteksi sebagai Django.
- Bila kamu lebih suka mengisi Root Directory dengan `siakad`, konfigurasi cadangan
  `siakad/vercel.json` dan `siakad/.python-version` juga sudah disiapkan.
- Build akan menjalankan instalasi dependency + `collectstatic` otomatis. Static file
  dilayani CDN Vercel dari `STATIC_ROOT`.
- Setiap push ke `main` akan deploy ulang.

### 10.3 Unggahan file (media)

Filesystem Vercel **read-only** dan `/tmp` hanya sementara. Tanpa storage eksternal, file
unggahan akan hilang saat instance didaur ulang. Untuk permanen, isi variabel S3-compatible
(AWS S3, Cloudflare R2, Supabase Storage, MinIO):

```text
AWS_STORAGE_BUCKET_NAME=nama-bucket
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_S3_REGION_NAME=ap-southeast-1
AWS_S3_ENDPOINT_URL=...          # untuk R2/Supabase/MinIO
AWS_S3_CUSTOM_DOMAIN=...         # bila memakai domain publik/CDN
AWS_QUERYSTRING_AUTH=0           # 0 bila bucket publik
```

### 10.4 Catatan penting

- **Email/OTP**: di Vercel default-nya `console.EmailBackend`, jadi kode OTP muncul di
  **Vercel → Deployments → Functions → Logs**. Ini disengaja; domain email di database
  adalah domain asli kampus.
- **Tugas terjadwal** (`pengingat_tugas`, `kirim_email`) tidak berjalan otomatis di Vercel.
  Jalankan manual lewat laptop, atau buat cron eksternal yang memanggil endpoint/perintah.
- **Batas ukuran request** Vercel Functions adalah 4,5 MB; unggahan lebih besar akan ditolak.
- **Region**: `vercel.json` memakai `sin1` (Singapura) agar dekat dengan Indonesia. Samakan
  dengan region database agar tidak lambat; ubah bila database berada di region lain.
- Jangan commit `.env`, `.vercel`, atau kredensial database ke GitHub.
