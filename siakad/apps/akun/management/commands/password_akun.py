"""Password awal setiap akun (tanpa alur aktivasi).

    python manage.py password_akun                         # aktifkan akun yang belum punya password + tulis akun_password.csv
    python manage.py password_akun 25083010122             # tampilkan password akun tertentu (NPM/NIP), tanpa menulis file
    python manage.py password_akun 25083010122 198501...   # boleh lebih dari satu

Password awal TIDAK disimpan sebagai teks di database (hanya hash-nya). Perintah ini menghitungnya ulang
dari SECRET_KEY + NPM/NIP (apps.akun.services.password_awal), lalu mencocokkannya ke hash di database:
- cocok                  -> password awal ditampilkan
- akun demo              -> SiakadDemo#2026
- tidak cocok            -> "sudah diganti pemilik akun" (lewat Lupa password); password lama tidak bisa dilihat
Jika SECRET_KEY di .env diganti, semua password awal ikut berubah: jalankan perintah ini dengan --ulang.

File akun_password.csv berisi password teks biasa: masuk .gitignore, jangan di-commit atau dibagikan.
"""
from __future__ import annotations

import csv
from pathlib import Path

from django.conf import settings
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX, check_password
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.akun.models import Akun
from apps.master.models import Dosen, Mahasiswa, SemesterAkademik
from apps.akun.services import (
    GRUP_DEMO,
    PASSWORD_DEMO,
    hash_password_awal,
    identitas_aktif,
    password_awal,
)

FILE = "akun_password.csv"
URUTAN_PERAN = {"mahasiswa": 0, "dosen": 1}


class Command(BaseCommand):
    help = "Aktifkan akun yang belum punya password (password awal masing-masing) dan cetak daftar password awal."

    def add_arguments(self, parser):
        parser.add_argument("username", nargs="*", help="NPM/NIP yang ingin dilihat passwordnya")
        parser.add_argument("--ulang", action="store_true",
                            help="Setel ulang SEMUA akun non-demo ke password awal (password yang sudah diganti pemilik ikut hilang)")

    def handle(self, *args, **opts):
        if not Group.objects.filter(name=GRUP_DEMO).exists():
            raise CommandError("Grup 'Akun Demo' belum ada. Jalankan dulu: python manage.py migrate")

        diaktifkan = self._aktifkan(opts["ulang"])
        if diaktifkan:
            self.stdout.write(self.style.SUCCESS(f"{diaktifkan} akun diberi password awal."))

        qs = (Akun.objects.filter(is_superuser=False).select_related("mahasiswa", "dosen")
              .prefetch_related("groups"))
        if opts["username"]:
            akun = {a.username: a for a in qs.filter(username__in=opts["username"])}
            for u in opts["username"]:
                a = akun.get(u)
                if a is None:
                    self.stdout.write(self.style.ERROR(f"{u}: tidak ditemukan"))
                    continue
                pw, ket = self._password(a)
                self.stdout.write(f"{a.username}  {a.nama_tampilan}  ({a.get_peran_display()})\n"
                                  f"  password: {pw or '-'}{'  [' + ket + ']' if ket else ''}")
            return

        info = self._info_dosen()
        baris = []
        for a in sorted(qs, key=lambda x: (URUTAN_PERAN.get(x.peran, 9), -info.get(x.dosen_id, (0, 0))[0], x.username)):
            pw, ket = self._password(a)
            if a.dosen_id:
                kelas, wali = info.get(a.dosen_id, (0, 0))
                isi = f"mengampu {kelas} kelas semester aktif" if kelas else "tidak mengampu kelas semester aktif"
                if wali:
                    isi += f", wali {wali} mahasiswa"
                ket = f"{ket}; {isi}" if ket else isi
            baris.append([a.get_peran_display(), a.username, a.nama_tampilan, a.email, pw, ket])
        path = Path(settings.BASE_DIR) / FILE
        with path.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig agar Excel membaca huruf dengan benar
            tulis = csv.writer(f, delimiter=";")
            tulis.writerow(["peran", "npm_nip", "nama", "email", "password", "keterangan"])
            for peran, user, nama, email, pw, ket in baris:
                # ="..." agar Excel tidak mengubah NPM/NIP panjang menjadi 2,51E+10
                tulis.writerow([peran, f'="{user}"', nama, email, pw, ket])
        aktif = sum(1 for b in baris if b[4])
        self.stdout.write(f"Daftar {len(baris)} akun ({aktif} bisa login) ditulis ke {path}")
        self.stdout.write("  File berisi password teks biasa: jangan di-commit atau dibagikan.")
        self.stdout.write("  Lihat satu akun: python manage.py password_akun <NPM/NIP>")
        ngajar = [b for b in baris if "mengampu " in b[5] and "tidak mengampu" not in b[5] and b[4]]
        self.stdout.write(f"  Dosen yang mengampu kelas semester aktif: {len(ngajar)} (di CSV diurutkan paling atas). Contoh:")
        for b in ngajar[:3]:
            self.stdout.write(f"    {b[1]}  {b[2]}  password: {b[4]}  ({b[5]})")

    def _aktifkan(self, ulang: bool) -> int:
        """Beri password awal ke akun yang belum punya password (sisa alur aktivasi lama)."""
        qs = Akun.objects.filter(is_superuser=False).select_related("mahasiswa", "dosen")
        if ulang:
            qs = qs.exclude(groups__name=GRUP_DEMO)
        else:
            qs = qs.filter(password__startswith=UNUSABLE_PASSWORD_PREFIX)
        sekarang = timezone.now()
        ubah = []
        for a in qs:
            a.password = hash_password_awal(password_awal(a.username))
            a.is_active = identitas_aktif(a)
            a.gagal_login = 0
            a.terkunci_sampai = None
            if a.is_active and a.diaktivasi_at is None:
                a.diaktivasi_at = sekarang
            ubah.append(a)
        with transaction.atomic():
            Akun.objects.bulk_update(ubah, ["password", "is_active", "gagal_login", "terkunci_sampai", "diaktivasi_at"],
                                     batch_size=500)
        return len(ubah)

    @staticmethod
    def _info_dosen() -> dict[int, tuple[int, int]]:
        """dosen_id -> (jumlah kelas diampu di semester aktif, jumlah mahasiswa bimbingan aktif)."""
        sem = SemesterAkademik.aktif()
        qs = Dosen.objects.annotate(
            kelas=Count("pengampuan", filter=Q(pengampuan__kelas__semester=sem), distinct=True),
            wali=Count("mahasiswa_bimbingan", filter=Q(mahasiswa_bimbingan__status=Mahasiswa.Status.AKTIF), distinct=True),
        ).values_list("id", "kelas", "wali")
        return {i: (k if sem else 0, w) for i, k, w in qs}

    @staticmethod
    def _password(a: Akun) -> tuple[str, str]:
        if not a.is_active:
            return "", "tidak aktif (status akademik)"
        demo = any(g.name == GRUP_DEMO for g in a.groups.all())
        if demo and check_password(PASSWORD_DEMO, a.password):
            return PASSWORD_DEMO, "akun demo"
        awal = password_awal(a.username)
        if check_password(awal, a.password):
            return awal, ""
        return "", "sudah diganti pemilik akun"
