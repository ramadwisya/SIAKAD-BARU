"""Kirim email yang menunggu di tabel antrean_email.

Jalankan berkala (mis. tiap 1 menit lewat Windows Task Scheduler):
    python manage.py kirim_email
"""
from __future__ import annotations

from django.core.mail import EmailMultiAlternatives
from django.core.management.base import BaseCommand
from django.db.models import F
from django.utils import timezone

from apps.notifikasi.models import AntreanEmail

MAKS_PERCOBAAN = 5


class Command(BaseCommand):
    help = "Kirim email PENDING dari antrean_email."

    def add_arguments(self, parser):
        parser.add_argument("--batas", type=int, default=100, help="Jumlah email maksimal per jalan.")

    def handle(self, *args, **opts):
        antrean = AntreanEmail.objects.filter(status=AntreanEmail.Status.PENDING).order_by("dibuat_at")[: opts["batas"]]
        terkirim = gagal = 0
        for email in antrean:
            pesan = EmailMultiAlternatives(subject=email.subjek, body=email.isi_teks, to=[email.ke])
            if email.isi_html:
                pesan.attach_alternative(email.isi_html, "text/html")
            try:
                pesan.send()
            except Exception as err:  # noqa: BLE001 - simpan pesan error apa pun untuk dicek admin
                status = AntreanEmail.Status.GAGAL if email.percobaan + 1 >= MAKS_PERCOBAAN else email.status
                AntreanEmail.objects.filter(pk=email.pk).update(
                    percobaan=F("percobaan") + 1, error=str(err)[:1000], status=status
                )
                gagal += 1
            else:
                AntreanEmail.objects.filter(pk=email.pk).update(
                    status=AntreanEmail.Status.TERKIRIM, terkirim_at=timezone.now(), percobaan=F("percobaan") + 1
                )
                terkirim += 1
        self.stdout.write(f"Terkirim {terkirim}, gagal {gagal}.")
