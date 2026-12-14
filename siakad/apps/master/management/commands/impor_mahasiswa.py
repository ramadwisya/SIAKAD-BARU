"""Impor daftar mahasiswa dari file CSV (dibuat sendiri dari Excel) ke database lokal.

    python manage.py impor_mahasiswa data\\angkatan.csv --cek     # periksa saja, tidak menyimpan apa pun
    python manage.py impor_mahasiswa data\\angkatan.csv           # simpan
    python manage.py impor_mahasiswa data\\angkatan.csv --hapus   # hapus lagi mahasiswa hasil impor dari file itu

Format CSV (baris pertama = judul kolom, pemisah koma atau titik koma, Excel "CSV UTF-8" juga bisa):
    npm,nama,jenis_kelamin
    25083010123,Nama Lengkap,P
Kolom jenis_kelamin (L/P) boleh tidak ada; kosong dianggap L.

Yang dibuat untuk setiap baris:
- mahasiswa (angkatan dari 2 digit awal NPM, prodi Sains Data, dosen wali & golongan UKT dari opsi)
- akun LANGSUNG AKTIF dengan password awal masing-masing (lihat: python manage.py password_akun <NPM>),
  email "<npm>.demo@student.upnjatim.ac.id"
  agar tidak sama dengan alamat email kampus sungguhan
- tagihan UKT semester aktif dan semester KRS berikutnya, dilunasi lewat pembayaran (trigger)
- KRS semester aktif berisi kelas paket semesternya, status Disetujui (agar muncul di kelas)
Tidak dibuat: nilai semester lalu (Hasil Studi dan IPK kosong).

NPM yang sudah ada di database DILEWATI, tidak ditimpa: data contoh (nilai, UKT) milik NPM itu
tidak boleh menempel ke nama orang sungguhan.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.administrasi import krs as krs_svc
from apps.administrasi.models import Krs, KrsDetail
from apps.akun.models import Akun
from apps.akun.services import GRUP_DEMO, hash_password_awal, password_awal
from apps.keuangan.models import Pembayaran, TagihanUKT
from apps.master.models import Dosen, Kelas, KelompokUKT, Mahasiswa, Prodi, SemesterAkademik

POLA_NPM = re.compile(r"^\d{11}$")
DOMAIN = "student.upnjatim.ac.id"


def _baca(path: Path) -> list[dict[str, str]]:
    teks = path.read_text(encoding="utf-8-sig")
    try:
        dialek = csv.Sniffer().sniff(teks.splitlines()[0], delimiters=",;\t")
    except (csv.Error, IndexError):
        dialek = csv.excel
    baris = []
    for r in csv.DictReader(teks.splitlines(), dialect=dialek):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        if any(r.values()):
            baris.append(r)
    return baris


class Command(BaseCommand):
    help = "Impor mahasiswa dari CSV (npm,nama[,jenis_kelamin]) beserta akun aktif, UKT, dan KRS."

    def add_arguments(self, parser):
        parser.add_argument("csv", type=Path, help="Path file CSV")
        parser.add_argument("--cek", action="store_true", help="Periksa isi file saja, tidak menyimpan")
        parser.add_argument("--hapus", action="store_true", help="Hapus mahasiswa hasil impor yang NPM-nya ada di file")
        parser.add_argument("--wali", help="NIP dosen wali (bawaan: dosen wali demo yang akunnya aktif)")
        parser.add_argument("--ukt", type=int, default=3, help="Golongan UKT 1-8 (bawaan 3)")

    # ------------------------------------------------------------------ validasi
    def _periksa(self, baris: list[dict[str, str]]) -> tuple[list[dict[str, str]], list[str]]:
        if not baris:
            raise CommandError("File kosong.")
        if "npm" not in baris[0] or "nama" not in baris[0]:
            raise CommandError(f"Kolom wajib: npm, nama. Kolom di file: {', '.join(baris[0])}")
        ada = set(Mahasiswa.objects.values_list("npm", flat=True))
        bersih, catatan, dilihat = [], [], set()
        for i, r in enumerate(baris, start=2):
            npm, nama = r["npm"], " ".join(r["nama"].split())
            jk = (r.get("jenis_kelamin") or r.get("jk") or "L").upper()[:1]
            if not POLA_NPM.match(npm):
                catatan.append(f"baris {i}: NPM '{npm}' harus 11 digit angka, dilewati")
            elif not nama or len(nama) > 100:
                catatan.append(f"baris {i}: nama kosong atau lebih dari 100 karakter, dilewati")
            elif jk not in ("L", "P"):
                catatan.append(f"baris {i}: jenis_kelamin '{jk}' harus L atau P, dilewati")
            elif npm in dilihat:
                catatan.append(f"baris {i}: NPM {npm} ganda di file, dilewati")
            elif npm in ada:
                catatan.append(f"baris {i}: NPM {npm} sudah ada di database (data contoh), dilewati")
            else:
                dilihat.add(npm)
                bersih.append({"npm": npm, "nama": nama, "jk": jk})
        return bersih, catatan

    # ------------------------------------------------------------------ simpan
    def handle(self, *args, **opts):
        path: Path = opts["csv"]
        if not path.exists():
            raise CommandError(f"File tidak ditemukan: {path}")
        baris = _baca(path)
        if opts["hapus"]:
            return self._hapus([r.get("npm", "") for r in baris])

        bersih, catatan = self._periksa(baris)
        for c in catatan:
            self.stdout.write(self.style.WARNING("  " + c))
        self.stdout.write(f"{len(bersih)} baris siap diimpor, {len(catatan)} dilewati.")
        if opts["cek"] or not bersih:
            return

        prodi = Prodi.objects.get(kode="SD")
        wali = self._wali(opts["wali"])
        ukt = KelompokUKT.objects.filter(golongan=opts["ukt"]).first()
        if ukt is None:
            raise CommandError("Golongan UKT tidak ditemukan (pakai 1-8).")
        aktif = SemesterAkademik.aktif()
        sem_krs = krs_svc.semester_krs()
        grup, _ = Group.objects.get_or_create(name="Mahasiswa")

        with transaction.atomic():
            for r in bersih:
                m = Mahasiswa.objects.create(
                    npm=r["npm"], nama=r["nama"], jenis_kelamin=r["jk"], angkatan=2000 + int(r["npm"][:2]),
                    prodi=prodi, dosen_wali=wali, kelompok_ukt=ukt, email=f"{r['npm']}.demo@{DOMAIN}",
                )
                akun = Akun.objects.create(username=m.npm, email=m.email, mahasiswa=m, is_active=True,
                                           diaktivasi_at=timezone.now(),
                                           password=hash_password_awal(password_awal(m.npm)))
                akun.groups.add(grup)
                for sem in {s.pk: s for s in (aktif, sem_krs) if s}.values():
                    self._ukt_lunas(m, sem)
                if aktif:
                    self._krs_aktif(m, aktif)
        self.stdout.write(self.style.SUCCESS(
            f"{len(bersih)} mahasiswa diimpor (akun langsung aktif, dosen wali {wali.nama_lengkap}). "
            "Password awal: python manage.py password_akun"))

    def _wali(self, nip: str | None) -> Dosen:
        if nip:
            d = Dosen.objects.filter(nip=nip).first()
            if d is None:
                raise CommandError(f"Dosen dengan NIP {nip} tidak ditemukan.")
            return d
        d = (Dosen.objects.filter(akun__groups__name=GRUP_DEMO, mahasiswa_bimbingan__isnull=False).distinct()
             .order_by("nip").first())
        if d is None:
            raise CommandError("Tidak ada dosen wali demo yang aktif. Pakai --wali <NIP>.")
        return d

    def _ukt_lunas(self, m: Mahasiswa, sem: SemesterAkademik) -> None:
        t = TagihanUKT.objects.create(
            mahasiswa=m, semester=sem, nominal=m.kelompok_ukt.nominal, no_va=f"88{m.npm}{sem.kode[2:]}",
            jatuh_tempo=sem.tgl_mulai,
        )
        Pembayaran.objects.create(tagihan=t, bank="BNI", no_referensi=f"IMP{sem.kode}{m.npm}", jumlah=t.nominal,
                                  dibayar_at=timezone.now())  # trg_pembayaran_ai -> LUNAS

    def _krs_aktif(self, m: Mahasiswa, sem: SemesterAkademik) -> None:
        with connection.cursor() as c:
            c.execute("SELECT fn_semester_ke(%s)", [m.pk])
            paket = int(c.fetchone()[0] or 1)
        kelas = list(Kelas.objects.filter(semester=sem, mata_kuliah__semester_paket=paket).select_related("mata_kuliah"))
        if not kelas:
            return
        sekarang = timezone.now()
        krs = Krs.objects.create(
            mahasiswa=m, semester=sem, status=Krs.Status.DISETUJUI, total_sks=sum(k.mata_kuliah.sks for k in kelas),
            diajukan_at=sekarang, diputuskan_at=sekarang, diputuskan_oleh=m.dosen_wali,
        )
        KrsDetail.objects.bulk_create([KrsDetail(krs=krs, kelas=k) for k in kelas])

    # ------------------------------------------------------------------ hapus
    def _hapus(self, daftar: list[str]) -> None:
        """Hanya menghapus mahasiswa hasil impor (email *.demo@...), tidak menyentuh data contoh."""
        mhs = Mahasiswa.objects.filter(npm__in=daftar, email__endswith=f".demo@{DOMAIN}")
        n = mhs.count()
        with transaction.atomic():
            tagihan = TagihanUKT.objects.filter(mahasiswa__in=mhs)
            Pembayaran.objects.filter(tagihan__in=tagihan).delete()
            tagihan.delete()
            Krs.objects.filter(mahasiswa__in=mhs).delete()
            Akun.objects.filter(mahasiswa__in=mhs).delete()
            for m in mhs:
                m.delete()
        self.stdout.write(self.style.SUCCESS(f"{n} mahasiswa hasil impor dihapus."))
