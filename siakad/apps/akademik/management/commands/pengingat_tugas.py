"""Jalankan pengingat tugas sekali (cadangan bila event_scheduler MySQL OFF, atau untuk demo).

    python manage.py pengingat_tugas            # buat notifikasi + antrean email yang jatuh tempo
    python manage.py pengingat_tugas --kirim    # sekaligus kirim antrean email (Mailpit)
"""
from __future__ import annotations

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection

from apps.akademik.tugas import jalankan_pengingat


class Command(BaseCommand):
    help = "Panggil sp_kirim_pengingat_tugas sekali (sama dengan satu putaran event ev_pengingat_tugas)."

    def add_arguments(self, parser):
        parser.add_argument("--kirim", action="store_true", help="Lanjut menjalankan kirim_email.")

    def handle(self, *args, **opts):
        with connection.cursor() as cursor:
            cursor.execute("SELECT @@GLOBAL.event_scheduler")
            status = cursor.fetchone()[0]
        n = jalankan_pengingat()
        self.stdout.write(self.style.SUCCESS(f"{n} pengingat baru dibuat."))
        if str(status).upper() != "ON":
            self.stdout.write(self.style.WARNING(
                "event_scheduler MySQL sedang OFF, jadi pengingat tidak berjalan otomatis. "
                "Tambahkan event_scheduler=ON di my.ini bagian [mysqld], lalu restart MySQL."))
        if opts["kirim"]:
            call_command("kirim_email")
