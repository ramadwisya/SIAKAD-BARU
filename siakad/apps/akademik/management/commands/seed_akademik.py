"""Isi data contoh modul Akademik (pertemuan, presensi, topik, materi, tugas) ke database yang SUDAH di-seed.

    python manage.py seed_akademik            # isi jika tabel akademik masih kosong
    python manage.py seed_akademik --hapus    # kosongkan tabel akademik dulu, lalu isi ulang

Tidak menyentuh data lain (mahasiswa, KRS, nilai, UKT). Untuk database baru cukup `seed_data`,
karena seed_data sudah memanggil pengisian yang sama.
"""
from __future__ import annotations

import random

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.akademik.models import Pertemuan, Presensi, Topik, Tugas
from apps.akademik.seed import hapus_akademik, isi_akademik, notifikasi_awal_tugas, pastikan_dosen_demo_mengajar
from apps.master.models import Prodi

SEED = 42


class Command(BaseCommand):
    help = "Isi data contoh modul Akademik (pertemuan, presensi, topik, materi, tugas)."

    def add_arguments(self, parser):
        parser.add_argument("--hapus", action="store_true", help="Kosongkan tabel akademik dulu.")

    def handle(self, *args, **opts):
        if connection.vendor != "mysql":
            raise CommandError("Butuh MySQL: presensi divalidasi trigger trg_presensi_bi.")
        if not Prodi.objects.exists():
            raise CommandError("Database masih kosong. Jalankan `python manage.py seed_data` dulu.")
        if opts["hapus"]:
            hapus_akademik()
            self.stdout.write("Tabel akademik dikosongkan.")
        elif Topik.objects.exists() or Presensi.objects.exists() or Tugas.objects.exists():
            raise CommandError("Data akademik sudah ada. Pakai --hapus untuk mengisi ulang.")

        with transaction.atomic():
            pastikan_dosen_demo_mengajar()
            hasil = isi_akademik(random.Random(SEED))
            hasil["notifikasi_tugas"] = notifikasi_awal_tugas()

        # Admin Prodi boleh melihat data akademik di panel admin.
        grup = Group.objects.filter(name="Admin Prodi").first()
        if grup:
            grup.permissions.add(*Permission.objects.filter(content_type__app_label="akademik"))

        self.stdout.write(self.style.SUCCESS("Selesai."))
        self.stdout.write(
            f"  {hasil['kelas']} kelas semester aktif, {hasil['topik']} topik, {hasil['materi']} materi\n"
            f"  {hasil['pertemuan_selesai']} pertemuan selesai, {hasil['presensi']} baris presensi "
            f"(divalidasi trigger trg_presensi_bi)\n"
            f"  Total pertemuan terjadwal: {Pertemuan.objects.count()}\n"
            f"  {hasil['nilai_berjalan']} nilai ETS semester aktif\n"
            f"  {hasil['tugas']} tugas, {hasil['pengumpulan']} pengumpulan (divalidasi trigger trg_pengumpulan_bi), "
            f"{hasil['notifikasi_tugas']} notifikasi tugas baru untuk akun aktif"
        )
        with connection.cursor() as c:
            c.execute("SELECT COUNT(*), SUM(layak_ujian = 0) FROM v_rekap_presensi r "
                      "JOIN semester_akademik s ON s.id = r.semester_id AND s.is_aktif = 1")
            total, kurang = c.fetchone()
        self.stdout.write(f"  v_rekap_presensi: {total} baris peserta-kelas, {kurang or 0} di bawah 80%")
