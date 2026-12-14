"""Isi database dengan data sintetis untuk pengembangan dan demo.

    python manage.py seed_data            # isi database kosong
    python manage.py seed_data --hapus    # kosongkan semua tabel dulu, lalu isi ulang

Semua nama, NPM, NIP, dan email dibuat oleh Faker (fiktif). Jangan memasukkan data asli.

Script ini sengaja TIDAK menghitung nilai akhir dan status lunas di Python:
- nilai akhir + huruf mutu diisi trigger saat baris nilai_komponen masuk;
- status tagihan "Lunas" diisi trigger saat baris pembayaran masuk.
Jadi menjalankan seed sekaligus menguji objek SQL di folder sql/mysql.
"""
from __future__ import annotations

import csv
import random
import shutil
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from faker import Faker

from apps.administrasi.models import BobotKomponen, Krs, KrsDetail, Nilai, NilaiKomponen
from apps.akademik.models import Presensi
from apps.administrasi.seed import isi_krs
from apps.akademik.seed import isi_akademik, notifikasi_awal_tugas, pastikan_dosen_demo_mengajar
from apps.akun.models import Akun
from apps.akun.services import GRUP_DEMO, PASSWORD_DEMO, hash_password_awal, password_awal
from apps.keuangan.models import Pembayaran, TagihanUKT
from apps.master.models import (
    Dosen,
    Kelas,
    KelasDosen,
    KelompokUKT,
    Mahasiswa,
    MataKuliah,
    PengaturanAkademik,
    PrasyaratMK,
    Prodi,
    SemesterAkademik,
    SkalaNilai,
)
from apps.pengumuman.models import Pengumuman

SEED = 42

SKALA = [  # huruf, bawah, atas, bobot, lulus (parameter penilaian prodi; ubah juga master/0003_skala_nilai_mbkm)
    ("A", 85, 100, "4.00", True),
    ("A-", 80, "84.99", "3.75", True),
    ("B+", 75, "79.99", "3.50", True),
    ("B", 70, "74.99", "3.00", True),
    ("B-", 65, "69.99", "2.75", True),
    ("C+", 60, "64.99", "2.50", True),
    ("C", 55, "59.99", "2.00", True),
    ("D", 50, "54.99", "1.00", True),
    ("E", 0, "49.99", "0.00", False),
]

# Kurikulum MBKM Program Studi Sains Data UPN "Veteran" Jawa Timur (Final Kurikulum MBKM 10-2022).
# Format: kode, nama, sks (teori + praktik), jenis, semester_paket, daftar prasyarat.
# Semester V-VII di kurikulum asli berisi MK wajib tambahan, MK pilihan, PKL/KKN kondisional, dan soft skills.
# Seed memasang paket saran yang mewakili pola itu (pilihan bertanda * = salah satu dari daftar MK pilihan)
# sehingga total kurikulum tetap 144 SKS.
KURIKULUM = [
    # Semester I (19 SKS)
    ("UV21007", "Pancasila", 2, "MKU", 1, []),
    ("UV21010", "Bahasa Inggris", 3, "MKU", 1, []),
    ("SD211101", "Matematika Sains Data I", 3, "MKR", 1, []),
    ("SD211102", "Pengantar Statistika", 3, "MKR", 1, []),
    ("SD211103", "Algoritma dan Pemrograman Dasar", 3, "MKR", 1, []),
    ("SD211105", "Pengantar Sains Data", 3, "MKR", 1, []),
    ("SD211110", "Elemen Kecerdasan Buatan", 2, "MKR", 1, []),
    # Semester II (19 SKS)
    ("UV21008", "Kewarganegaraan", 2, "MKU", 2, []),
    ("UV2100X", "Agama", 2, "MKU", 2, []),
    ("SD211106", "Matematika Sains Data II", 3, "MKR", 2, ["SD211101"]),
    ("SD211108", "Algoritma dan Pemrograman Lanjut", 3, "MKR", 2, ["SD211103"]),
    ("SD211109", "Konsep Basis Data", 3, "MKR", 2, ["SD211103"]),
    ("SD221137", "Data Wrangling", 3, "MKR", 2, ["SD211103", "SD211102"]),
    ("SD211113", "Statistika Komputasi", 3, "MKR", 2, ["SD211103", "SD211102"]),
    # Semester III (21 SKS)
    ("UV21011", "Bela Negara", 3, "MKU", 3, []),
    ("SD211111", "Matematika Diskrit", 3, "MKR", 3, ["SD211101", "SD211103"]),
    ("SD211112", "Aljabar Linier", 3, "MKR", 3, ["SD211101"]),
    ("SD211123", "Analisis Data Eksploratif", 3, "MKR", 3, ["SD221137"]),
    ("SD211114", "Statistika Regresi", 3, "MKR", 3, ["SD211102"]),
    ("SD211115", "Basis Data Lanjut", 3, "MKR", 3, ["SD211109"]),
    ("SD211118", "Analisis Numerik", 3, "MKR", 3, []),
    # Semester IV (19 SKS)
    ("UV21013", "Kepemimpinan", 2, "MKU", 4, []),
    ("UV21009", "Bahasa Indonesia", 2, "MKU", 4, []),
    ("SD211119", "Statistika Multivariat", 3, "MKR", 4, ["SD211112"]),
    ("SD211120", "Big Data", 3, "MKR", 4, ["SD211115"]),
    ("SD211124", "Machine Learning I", 3, "MKR", 4, ["SD211102", "SD211105"]),
    ("SD211125", "Data Mining I", 3, "MKR", 4, ["SD211102", "SD211105"]),
    ("SD211126", "Komputasi Awan", 3, "MKR", 4, []),
    # Semester V (21 SKS): MK wajib tambahan + MK pilihan*
    ("SD211128", "Data Mining II", 3, "MKR", 5, ["SD211125"]),
    ("SD211129", "Machine Learning II", 3, "MKR", 5, ["SD211124"]),
    ("SD211130", "Deep Learning", 3, "MKR", 5, ["SD211110", "SD211124"]),
    ("SD211132", "Dasar Perencanaan Proyek Sains Data", 3, "MKR", 5, []),
    ("SD221201", "Statistika Nonparametrik", 3, "MKR", 5, []),
    ("SD221208", "Natural Language Processing", 3, "MKR", 5, []),
    ("SD221206", "Analitik Media Sosial", 3, "MKR", 5, []),
    # Semester VI (20 SKS): PKL + KKN + MK wajib tambahan + MK pilihan*
    ("SD211133", "Praktik Kerja Lapangan", 2, "MKR", 6, []),
    ("SD211127", "Kuliah Kerja Nyata", 2, "MKR", 6, []),
    ("SD211131", "Penelitian Sains Data", 3, "MKR", 6, []),
    ("SD221209", "Kecerdasan Bisnis", 3, "MKR", 6, []),
    ("SD221223", "Analisis Deret Waktu", 3, "MKR", 6, []),
    ("SD221236", "Data Storytelling", 2, "MKR", 6, []),
    ("SD221239", "Visi Komputer", 3, "MKR", 6, []),
    ("SD221234", "Keamanan Data dan Aplikasi", 2, "MKR", 6, []),
    # Semester VII (21 SKS). Seminar Proposal: syarat minimal 120 SKS (dicek manual, bukan prasyarat MK).
    ("SD211134", "Etika Profesi", 2, "MKR", 7, []),
    ("SD211135", "Seminar Proposal", 2, "MKR", 7, []),
    ("UV21012", "Kewirausahaan", 3, "MKU", 7, []),
    ("SD221205", "Proyek Basis Data", 3, "MKR", 7, []),
    ("SD221238", "Pengenalan Pola", 3, "MKR", 7, []),
    ("SD221204", "Kapita Selekta", 3, "MKR", 7, []),
    ("SD221235", "Deployment Aplikasi", 2, "MKR", 7, []),
    ("SD221241", "Internet of Things dan Aplikasinya", 3, "MKR", 7, []),
    # Semester VIII (4 SKS). Skripsi: minimal 135 SKS dan lulus Seminar Proposal.
    ("SD211136", "Skripsi", 4, "MKR", 8, ["SD211135"]),
]

# Semester: kode, tahun ajaran, jenis, mulai, selesai
SEMESTER = [
    ("20241", "2024/2025", "GANJIL", date(2024, 9, 2), date(2025, 1, 31)),
    ("20242", "2024/2025", "GENAP", date(2025, 2, 17), date(2025, 7, 11)),
    ("20251", "2025/2026", "GANJIL", date(2025, 9, 1), date(2026, 1, 30)),
    ("20252", "2025/2026", "GENAP", date(2026, 2, 16), date(2026, 7, 10)),
    ("20261", "2026/2027", "GANJIL", date(2026, 8, 31), date(2027, 1, 29)),
]
KODE_AKTIF = "20261"
ANGKATAN = [2024, 2025, 2026]
# Jumlah mahasiswa per angkatan. Angkatan 2025 mengikuti ukuran angkatan asli Sains Data (NPM 25083010001-153)
# dengan proporsi jenis kelamin yang sama (66 L, 87 P). Nama tetap dibuat acak (Faker): tidak ada nama asli.
MAHASISWA_PER_ANGKATAN = {2024: 40, 2025: 153, 2026: 40}
LAKI_LAKI_PER_ANGKATAN = {2025: 66}
# Daftar dosen (nama sintetis) dari dataset kelompok; NIP dibuat seed dengan digit jenis kelamin yang sesuai.
DOSEN_CSV = Path(__file__).resolve().parents[2] / "data" / "dosen.csv"
JUMLAH_DOSEN_WALI = 12  # dibatasi agar tiap dosen wali punya cukup bimbingan untuk demo perwalian
# Satu kelas per mata kuliah menampung satu angkatan penuh (153 mahasiswa), jadi kuota dinaikkan.
KUOTA_KELAS = 160
# Akun mahasiswa demo untuk presentasi (atas permintaan pemilik nama). Satu-satunya nama yang tidak dibuat Faker.
# UKT semester aktif dibuat lunas dan KRS-nya disetujui agar semua fitur bisa didemokan.
DEMO_NPM = "25083010118"
DEMO_NAMA = "Farel Ilfi Rohman"
DEMO_JK = "L"
UKT = [500_000, 1_000_000, 2_400_000, 3_400_000, 4_400_000, 5_000_000, 6_000_000, 7_000_000]
SLOT = [(h, j) for h in range(1, 6) for j in (time(7, 0), time(9, 40), time(13, 0))]
BANK = ["BNI", "BRI", "Mandiri", "BTN", "BSI"]


class Command(BaseCommand):
    help = "Isi database dengan data sintetis (mahasiswa, dosen, kurikulum, nilai, UKT, pengumuman)."

    def add_arguments(self, parser):
        parser.add_argument("--hapus", action="store_true", help="Kosongkan semua tabel dulu (flush).")

    def handle(self, *args, **opts):
        if connection.vendor != "mysql":
            raise CommandError("seed_data membutuhkan MySQL karena nilai dan pelunasan diisi trigger MySQL.")
        if opts["hapus"]:
            shutil.rmtree(Path(settings.MEDIA_ROOT) / "materi", ignore_errors=True)  # file materi contoh lama
            call_command("flush", interactive=False, verbosity=0)
            self.stdout.write("Semua tabel dikosongkan.")
        elif Prodi.objects.exists():
            raise CommandError("Database sudah berisi data. Pakai --hapus untuk mengisi ulang.")

        self.rng = random.Random(SEED)
        self.fake = Faker("id_ID")
        self.fake.seed_instance(SEED)
        self.sekarang = timezone.now()

        with transaction.atomic():
            self._referensi()
            self._orang()
            self._kurikulum_dan_kelas()
            self._ukt()
            self._krs_dan_nilai()
            self.stdout.write("Pertemuan, presensi, dan materi semester aktif (divalidasi trigger)...")
            isi_akademik(self.rng)
            self._akun()
            pastikan_dosen_demo_mengajar()  # pengampu dibagi acak; dosen demo dijamin punya kelas
            notifikasi_awal_tugas()  # butuh akun demo yang sudah aktif
            self.stdout.write("Semester genap: kelas, tagihan UKT, KRS contoh (lewat sp_ajukan_krs)...")
            isi_krs(self.rng)
            self._pengumuman()

        self._ringkasan()

    # ------------------------------------------------------------------ referensi
    def _referensi(self) -> None:
        self.stdout.write("Referensi...")
        PengaturanAkademik.objects.bulk_create([
            PengaturanAkademik(kunci="max_sks", nilai="24", keterangan="Batas SKS per semester (BR-04); paket kurikulum 19-23 SKS"),
            PengaturanAkademik(kunci="min_hadir_ujian_persen", nilai="80", keterangan="Syarat ETS/EAS (BR-12)"),
            PengaturanAkademik(kunci="jumlah_pertemuan", nilai="15", keterangan="Pertemuan per mata kuliah"),
        ])
        SkalaNilai.objects.bulk_create([
            SkalaNilai(huruf=h, batas_bawah=Decimal(str(b)), batas_atas=Decimal(str(a)), bobot=Decimal(w), lulus=l)
            for h, b, a, w, l in SKALA
        ])
        KelompokUKT.objects.bulk_create([KelompokUKT(golongan=i + 1, nominal=Decimal(n)) for i, n in enumerate(UKT)])
        # Di MySQL bulk_create TIDAK mengisi primary key objek, jadi baca ulang dari database.
        self.kelompok = list(KelompokUKT.objects.order_by("golongan"))
        self.prodi = Prodi.objects.create(kode="SD", nama="Sains Data", jenjang="S1")

        # BR-14: bobot lewat procedure agar total 100 divalidasi database.
        with connection.cursor() as cursor:
            cursor.execute("CALL sp_set_bobot_prodi(%s, %s, %s, %s)", [self.prodi.id, 30, 35, 35])  # Tugas, ETS, EAS

        self.semester = {}
        for kode, ta, jenis, mulai, selesai in SEMESTER:
            aktif = kode == KODE_AKTIF
            krs_mulai = timezone.make_aware(datetime.combine(mulai - timedelta(days=21), time(8)))
            self.semester[kode] = SemesterAkademik.objects.create(
                kode=kode, tahun_ajaran=ta, jenis=jenis, tgl_mulai=mulai, tgl_selesai=selesai,
                krs_mulai=krs_mulai, krs_selesai=krs_mulai + timedelta(days=14), is_aktif=aktif,
            )

    # ------------------------------------------------------------------ orang
    def _email(self, nama: str, domain: str, dipakai: set[str]) -> str:
        dasar = ".".join(nama.lower().replace(",", "").replace("'", "").split()[:2])
        email, i = f"{dasar}@{domain}", 2
        while email in dipakai:
            email, i = f"{dasar}{i}@{domain}", i + 1
        dipakai.add(email)
        return email

    def _nip(self, jk: str | None = None) -> str:
        """NIP 18 digit fiktif: tgl lahir (8) + TMT (6) + jenis kelamin (1: L, 2: P) + urut (3). Dijamin unik."""
        if not hasattr(self, "_nip_dipakai"):
            self._nip_dipakai: set[str] = set()
        while True:
            nip = (
                f"19{self.rng.randint(70, 95)}{self.rng.randint(1, 12):02d}{self.rng.randint(1, 28):02d}"
                f"20{self.rng.randint(10, 24)}{self.rng.randint(1, 12):02d}"
                f"{ {'L': 1, 'P': 2}.get(jk or '', self.rng.randint(1, 2)) }"
                f"{self.rng.randint(1, 999):03d}"
            )
            if nip not in self._nip_dipakai:
                self._nip_dipakai.add(nip)
                return nip

    def _orang(self) -> None:
        self.stdout.write("Dosen dan mahasiswa...")
        email_dipakai: set[str] = set()
        gelar = ["S.Kom., M.Kom.", "S.Si., M.Si.", "S.T., M.T.", "S.Stat., M.Stat.", "M.Kom., Ph.D."]

        with DOSEN_CSV.open(encoding="utf-8") as f:
            daftar_dosen = [(b["nama"].strip(), b["jenis_kelamin"].strip().upper()) for b in csv.DictReader(f)]
        self.dosen = []
        for i, (nama, jk) in enumerate(daftar_dosen):
            self.dosen.append(Dosen.objects.create(
                nip=self._nip(jk), nidn=f"07{self.rng.randint(10_000_000, 99_999_999)}", nama=nama,
                gelar_depan="Dr." if i % 4 == 0 else "", gelar_belakang=self.rng.choice(gelar),
                email=self._email(nama, "lecturer.upnjatim.ac.id", email_dipakai), prodi=self.prodi,
            ))
        self.kaprodi = self.dosen[0]
        self.prodi.kaprodi = self.kaprodi
        self.prodi.save(update_fields=["kaprodi"])

        # Dulu di sini dibuat 2 akun staf (Admin Prodi, Keuangan). Peran itu kini dipegang Superadmin, tetapi
        # urutan pemanggilan RNG/Faker dipertahankan agar nama, NIP, dan data mahasiswa yang dihasilkan tetap sama.
        for _ in range(2):
            self._nip()
            self.fake.first_name()
            self.fake.last_name()

        wali = self.dosen[1:1 + JUMLAH_DOSEN_WALI]  # kaprodi tidak menjadi dosen wali
        self.mahasiswa: list[Mahasiswa] = []
        urut = 0
        for angkatan in ANGKATAN:
            jumlah = MAHASISWA_PER_ANGKATAN[angkatan]
            if angkatan in LAKI_LAKI_PER_ANGKATAN:
                urutan_jk = ["L"] * LAKI_LAKI_PER_ANGKATAN[angkatan] + ["P"] * (jumlah - LAKI_LAKI_PER_ANGKATAN[angkatan])
                self.rng.shuffle(urutan_jk)
            else:
                urutan_jk = [self.rng.choice("LP") for _ in range(jumlah)]
            for n in range(1, jumlah + 1):
                jk = urutan_jk[n - 1]
                if f"{angkatan % 100:02d}08301{n:04d}" == DEMO_NPM:
                    jk = DEMO_JK
                if jk == "L":
                    nama = f"{self.fake.first_name_male()} {self.fake.last_name_male()}"
                else:
                    nama = f"{self.fake.first_name_female()} {self.fake.last_name_female()}"
                npm = f"{angkatan % 100:02d}08301{n:04d}"
                if npm == DEMO_NPM:
                    nama = DEMO_NAMA
                self.mahasiswa.append(Mahasiswa(
                    npm=npm, nama=nama, jenis_kelamin=jk, tempat_lahir=self.fake.city(),
                    tanggal_lahir=date(angkatan - 18, self.rng.randint(1, 12), self.rng.randint(1, 28)),
                    angkatan=angkatan, prodi=self.prodi, dosen_wali=wali[urut % len(wali)],
                    kelompok_ukt=self.rng.choice(self.kelompok), email=f"{npm}@student.upnjatim.ac.id",
                    no_hp=f"08{self.rng.randint(1_000_000_000, 9_999_999_999)}", alamat=self.fake.address(),
                ))
                urut += 1
        Mahasiswa.objects.bulk_create(self.mahasiswa)
        self.mahasiswa = list(Mahasiswa.objects.select_related("kelompok_ukt", "dosen_wali").order_by("npm"))

        # Satu mahasiswa angkatan 2024 pernah cuti di 20251: tidak ada tagihan/KRS di semester itu.
        self.mhs_cuti = next(m for m in self.mahasiswa if m.angkatan == 2024)

    # ------------------------------------------------------------------ kurikulum
    def _kurikulum_dan_kelas(self) -> None:
        self.stdout.write("Kurikulum dan kelas...")
        self.mk = {}
        for kode, nama, sks, jenis, paket, _ in KURIKULUM:
            self.mk[kode] = MataKuliah.objects.create(
                kode=kode, nama=nama, sks=sks, jenis=jenis, semester_paket=paket,
                prodi=self.prodi if jenis == "MKR" else None,
            )
        for kode, *_, prasyarat in KURIKULUM:
            for p in prasyarat:
                PrasyaratMK.objects.create(mata_kuliah=self.mk[kode], prasyarat=self.mk[p])

        # Satu kelas per mata kuliah paket per semester; slot jadwal dibagi agar tidak bentrok dalam satu paket.
        self.kelas: dict[tuple[str, str], Kelas] = {}
        self.koordinator: dict[int, Dosen] = {}
        for kode_sem, sem in self.semester.items():
            paket_dibuka = (1, 3, 5) if sem.jenis == "GANJIL" else (2, 4, 6)
            for paket in paket_dibuka:
                daftar = [m for m in self.mk.values() if m.semester_paket == paket]
                slot = self.rng.sample(SLOT, len(daftar))
                for (hari, mulai), mk in zip(slot, daftar):
                    selesai = (datetime.combine(date.today(), mulai) + timedelta(minutes=50 * mk.sks)).time()
                    kelas = Kelas.objects.create(
                        mata_kuliah=mk, semester=sem, hari=hari, jam_mulai=mulai, jam_selesai=selesai,
                        kode_kelas=("G" if mk.jenis == "MKU" else "D") + f"{self.rng.randint(100, 599)}",
                        ruang=f"GKB {self.rng.randint(1, 4)}.{self.rng.randint(1, 12):02d}", kuota=KUOTA_KELAS,
                    )
                    dosen = self.rng.choice(self.dosen)
                    KelasDosen.objects.create(kelas=kelas, dosen=dosen, peran="KOORDINATOR")
                    self.koordinator[kelas.pk] = dosen
                    self.kelas[(kode_sem, mk.kode)] = kelas

    # ------------------------------------------------------------------ jalur studi
    def _semester_mahasiswa(self, mhs: Mahasiswa) -> list[tuple[str, int]]:
        """Daftar (kode semester, paket) yang dijalani mahasiswa sampai semester aktif."""
        hasil, paket = [], 0
        for kode, *_ in SEMESTER:
            if int(kode[:4]) < mhs.angkatan:
                continue
            paket += 1  # paket tetap bertambah saat cuti agar paket ganjil jatuh di semester ganjil
            if mhs.pk == self.mhs_cuti.pk and kode == "20251":
                continue  # cuti: tidak ada KRS dan tagihan; paket 3 diulang di kemudian hari
            hasil.append((kode, paket))
        return hasil

    # ------------------------------------------------------------------ UKT
    def _ukt(self) -> None:
        self.stdout.write("Tagihan dan pembayaran UKT (pelunasan oleh trigger)...")
        self.tagihan: dict[tuple[int, str], TagihanUKT] = {}
        pembayaran: list[Pembayaran] = []
        ref = 0

        for mhs in self.mahasiswa:
            for kode, _ in self._semester_mahasiswa(mhs):
                sem = self.semester[kode]
                tagihan = TagihanUKT.objects.create(
                    mahasiswa=mhs, semester=sem, nominal=mhs.kelompok_ukt.nominal,
                    no_va=f"88{mhs.npm}{kode[2:]}", jatuh_tempo=sem.tgl_mulai - timedelta(days=7),
                )
                self.tagihan[(mhs.pk, kode)] = tagihan
                dibayar = timezone.make_aware(datetime.combine(sem.tgl_mulai - timedelta(days=10), time(10)))

                acak = self.rng.random()
                if kode != KODE_AKTIF or acak < 0.80 or mhs.npm == DEMO_NPM:
                    ref += 1
                    pembayaran.append(Pembayaran(
                        tagihan=tagihan, bank=self.rng.choice(BANK), no_referensi=f"REF{ref:08d}",
                        jumlah=tagihan.nominal, dibayar_at=dibayar,
                    ))
                elif acak < 0.88:
                    # Dulu: dicicil (termin 1 dibayar). Kini UKT dibayar penuh; urutan RNG dijaga agar data
                    # KRS, nilai, dan presensi yang dihasilkan tetap sama seperti sebelumnya.
                    self.rng.choice([2, 3])
                    ref += 1
                    pembayaran.append(Pembayaran(
                        tagihan=tagihan, bank=self.rng.choice(BANK), no_referensi=f"REF{ref:08d}",
                        jumlah=tagihan.nominal, dibayar_at=dibayar,
                    ))
                # sisanya: belum bayar (tidak boleh mengisi KRS semester aktif)

        # bulk_create tetap memicu trigger per baris -> trg_pembayaran_ai mengubah status tagihan.
        Pembayaran.objects.bulk_create(pembayaran, batch_size=500)

    # ------------------------------------------------------------------ KRS + nilai
    def _krs_dan_nilai(self) -> None:
        self.stdout.write("KRS dan nilai komponen (nilai akhir dihitung trigger)...")
        komponen: list[NilaiKomponen] = []

        for mhs in self.mahasiswa:
            kemampuan = self.rng.gauss(74, 8)  # "kemampuan dasar" agar nilai tiap mahasiswa konsisten
            for kode, paket in self._semester_mahasiswa(mhs):
                sem = self.semester[kode]
                aktif = kode == KODE_AKTIF
                if aktif:
                    boleh = self._boleh_krs(mhs.pk, sem.pk)
                    if not boleh:
                        continue  # BR-03: UKT belum lunas -> tidak ada KRS
                    status = "DIAJUKAN" if self.rng.random() < 0.15 and mhs.npm != DEMO_NPM else "DISETUJUI"
                else:
                    status = "DISETUJUI"

                mk_paket = [m for m in self.mk.values() if m.semester_paket == paket]
                krs = Krs.objects.create(
                    mahasiswa=mhs, semester=sem, status=status, total_sks=sum(m.sks for m in mk_paket),
                    diajukan_at=self.sekarang, diputuskan_at=self.sekarang if status == "DISETUJUI" else None,
                    diputuskan_oleh=mhs.dosen_wali if status == "DISETUJUI" else None,
                )
                KrsDetail.objects.bulk_create([KrsDetail(krs=krs, kelas=self.kelas[(kode, m.kode)]) for m in mk_paket])
                details = list(KrsDetail.objects.filter(krs=krs))  # baca ulang untuk mendapat PK
                if aktif:
                    continue  # semester berjalan: nilai belum ada
                for d in details:
                    dasar = kemampuan + self.rng.gauss(0, 7)
                    # Urutan undian RNG dipertahankan (termasuk slot KUIS lama) agar data seed lain tidak bergeser;
                    # nilai KUIS tidak disimpan karena nilai akhir kini hanya Tugas 30% + ETS 35% + EAS 35%.
                    for nama, geser in (("TUGAS", 6), ("KUIS", 2), ("ETS", -2), ("EAS", -1)):
                        nilai = max(0.0, min(100.0, dasar + geser + self.rng.gauss(0, 5)))
                        if nama == "KUIS":
                            continue
                        komponen.append(NilaiKomponen(
                            krs_detail=d, komponen=nama, nilai=Decimal(f"{nilai:.2f}"),
                            diinput_oleh=self.koordinator[d.kelas_id],
                        ))

        NilaiKomponen.objects.bulk_create(komponen, batch_size=1000)
        # Kunci semua nilai semester yang sudah lewat (trg_nilai_au mencatat penguncian di audit_log).
        # Semester aktif belum punya nilai, jadi semua nilai yang ada adalah semester lampau.
        Nilai.objects.filter(dikunci=False).update(dikunci=True)

    def _boleh_krs(self, mahasiswa_id: int, semester_id: int) -> bool:
        with connection.cursor() as cursor:
            cursor.execute("SELECT fn_boleh_krs(%s, %s)", [mahasiswa_id, semester_id])
            return bool(cursor.fetchone()[0])

    # ------------------------------------------------------------------ akun
    def _akun(self) -> None:
        self.stdout.write("Akun (langsung aktif, password awal masing-masing) dan grup peran...")
        # Tiga peran: Superadmin (is_superuser, semua hak di panel admin), Dosen, Mahasiswa.
        grup = {nama: Group.objects.get_or_create(name=nama)[0] for nama in ("Mahasiswa", "Dosen")}

        # Tidak ada alur aktivasi: setiap akun langsung aktif dengan password awalnya sendiri
        # (HMAC dari SECRET_KEY + NPM/NIP, lihat apps.akun.services.password_awal). Mahasiswa yang
        # tidak berstatus AKTIF dan dosen nonaktif tetap dibuat, tetapi is_active = False.
        def buat(username: str, email: str, aktif: bool, **identitas) -> Akun:
            return Akun(username=username, email=email, password=hash_password_awal(password_awal(username)),
                        is_active=aktif, diaktivasi_at=self.sekarang if aktif else None, **identitas)

        akun_baru: list[Akun] = []
        for m in self.mahasiswa:
            akun_baru.append(buat(m.npm, m.email, m.status == Mahasiswa.Status.AKTIF, mahasiswa=m))
        for d in self.dosen:
            akun_baru.append(buat(d.nip, d.email, d.is_aktif, dosen=d))
        Akun.objects.bulk_create(akun_baru, batch_size=500)

        relasi = Akun.groups.through
        baris = []
        for a in Akun.objects.all():
            nama = {"mahasiswa": "Mahasiswa", "dosen": "Dosen"}.get(a.peran)
            if nama:
                baris.append(relasi(akun_id=a.pk, group_id=grup[nama].pk))
        relasi.objects.bulk_create(baris, batch_size=500)

        # Akun demo: password seragam SiakadDemo#2026 dan masuk grup "Akun Demo". Grup ini hanya penanda
        # untuk seed (akun demo dijamin punya kelas, UKT lunas, KRS belum diisi), bukan hak akses.
        mhs_demo = next(
            m for m in sorted(self.mahasiswa, key=lambda x: x.npm != DEMO_NPM)  # akun demo pilihan di depan
            if m.angkatan == 2025
            and Krs.objects.filter(mahasiswa=m, semester__kode=KODE_AKTIF, status="DISETUJUI").exists()
            and TagihanUKT.objects.filter(mahasiswa=m, semester__kode=KODE_AKTIF, status="LUNAS").exists()
        )
        self.demo = [
            ("Mahasiswa (sem. 3)", mhs_demo.npm),
            ("Dosen (wali + pengampu)", mhs_demo.dosen_wali.nip),
        ]
        grup_demo = Group.objects.get_or_create(name=GRUP_DEMO)[0]
        for _, username in self.demo:
            a = Akun.objects.get(username=username)
            a.set_password(PASSWORD_DEMO)
            a.is_active = True
            a.diaktivasi_at = self.sekarang
            a.save()
            a.groups.add(grup_demo)

        if not Akun.objects.filter(username="superadmin").exists():
            Akun.objects.create_superuser("superadmin", "superadmin@siakad.local", PASSWORD_DEMO)
        self.demo.append(("Superadmin", "superadmin"))

    # ------------------------------------------------------------------ pengumuman
    def _pengumuman(self) -> None:
        self.stdout.write("Pengumuman...")
        penulis = Akun.objects.get(username="superadmin")
        sem = self.semester[KODE_AKTIF]
        data = [
            ("UJIAN", True, "Ketentuan ETS Semester Ganjil 2026/2027",
             "Syarat mengikuti ETS: UKT lunas dan kehadiran minimal 80% dari pertemuan yang sudah berlangsung "
             "(izin dan sakit dihitung hadir). Nilai akhir = Tugas 30% + ETS 35% + EAS 35%.", 1),
            ("KEUANGAN", False, "Batas pembayaran UKT Semester Ganjil 2026/2027",
             f"Pembayaran UKT paling lambat {sem.tgl_mulai - timedelta(days=7):%d %B %Y} melalui virtual account. "
             "Bila ada kendala pembayaran, hubungi bagian akademik prodi sebelum jatuh tempo.", 5),
            ("AKADEMIK", False, "Jadwal pengisian KRS Semester Ganjil 2026/2027",
             "KRS diisi setelah UKT lunas. Batas 24 SKS per semester.", 30),
            ("UMUM", False, "Kuliah tamu: Machine Learning di industri",
             "Kuliah tamu terbuka untuk seluruh mahasiswa Sains Data di Gedung Kuliah Bersama.", 3),
            ("AKADEMIK", False, "Pemeliharaan sistem SIAKAD",
             "SIAKAD tidak dapat diakses sementara pada Sabtu pukul 22.00-24.00 WIB.", 8),
        ]
        for kategori, pin, judul, isi, hari_lalu in data:
            Pengumuman.objects.create(
                judul=judul, isi=isi, kategori=kategori, is_pinned=pin, penulis=penulis,
                publish_at=self.sekarang - timedelta(days=hari_lalu),
            )

    # ------------------------------------------------------------------ ringkasan
    def _ringkasan(self) -> None:
        sem = SemesterAkademik.objects.get(kode=KODE_AKTIF)
        status = {s: TagihanUKT.objects.filter(semester=sem, status=s).count() for s in ("LUNAS", "BELUM")}
        self.stdout.write(self.style.SUCCESS("\nSelesai."))
        self.stdout.write(
            f"  {Mahasiswa.objects.count()} mahasiswa, {Dosen.objects.count()} dosen, "
            f"{MataKuliah.objects.count()} mata kuliah, {Kelas.objects.count()} kelas"
        )
        self.stdout.write(
            f"  {NilaiKomponen.objects.count()} nilai komponen -> {Nilai.objects.filter(huruf__isnull=False).count()} "
            f"nilai akhir berhuruf (diisi trigger)"
        )
        self.stdout.write(
            f"  UKT {sem.kode}: {status['LUNAS']} lunas, {status['BELUM']} belum "
            f"(status diisi trigger pembayaran)"
        )
        self.stdout.write(f"  Presensi semester aktif: {Presensi.objects.count()} baris")
        self.stdout.write(f"  Bobot nilai: {', '.join(f'{b.komponen} {b.bobot:.0f}' for b in BobotKomponen.objects.all())}")
        self.stdout.write("\nAkun demo (password: " + PASSWORD_DEMO + "):")
        for label, username in self.demo:
            self.stdout.write(f"  {label:<20} {username}")
        self.stdout.write("Akun lain sudah aktif dengan password awal masing-masing.")
        call_command("password_akun", stdout=self.stdout)
