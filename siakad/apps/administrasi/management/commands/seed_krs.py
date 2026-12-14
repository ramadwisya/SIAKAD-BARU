"""Isi data contoh KRS semester Genap 2026/2027 ke database yang SUDAH di-seed.

    python manage.py seed_krs           # tambah semester genap, kelas, tagihan UKT, KRS contoh
    python manage.py seed_krs --hapus   # hapus dulu data genap contoh, lalu isi ulang

Periode KRS dibuka dari kemarin sampai 14 hari ke depan agar alur KRS bisa langsung didemokan.
"""
from __future__ import annotations

import random

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.administrasi.seed import KODE, hapus_krs, isi_krs
from apps.master.models import SemesterAkademik

SEED = 2026


class Command(BaseCommand):
    help = "Isi data contoh KRS semester Genap 2026/2027 (kelas, tagihan UKT, KRS bimbingan)."

    def add_arguments(self, parser):
        parser.add_argument("--hapus", action="store_true", help="Hapus data semester genap contoh dulu.")

    def handle(self, *args, **opts):
        if connection.vendor != "mysql":
            raise CommandError("seed_krs membutuhkan MySQL (aturan KRS ada di procedure MySQL).")
        if not SemesterAkademik.aktif():
            raise CommandError("Belum ada semester aktif. Jalankan `python manage.py seed_data` dulu.")
        with transaction.atomic():
            if opts["hapus"]:
                hapus_krs()
                self.stdout.write("Data semester genap contoh dihapus.")
            elif SemesterAkademik.objects.filter(kode=KODE, kelas__isnull=False).exists():
                raise CommandError("Data KRS genap sudah ada. Pakai --hapus untuk mengisi ulang.")
            hasil = isi_krs(random.Random(SEED))
        self.stdout.write(self.style.SUCCESS(
            f"Semester Genap 2026/2027: periode KRS dibuka 14 hari.\n"
            f"  {hasil['kelas']} kelas, {hasil['tagihan']} tagihan UKT (pelunasan oleh trigger), "
            f"{hasil['krs']} KRS contoh bimbingan dosen wali demo (lewat sp_ajukan_krs)"
        ))
