from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from apps.administrasi import krs as krs_svc
from apps.administrasi.models import Krs, KrsDetail
from apps.akademik.tugas import deadline_tracker
from apps.akun.models import Akun, BlokirIp
from apps.keuangan.models import TagihanUKT
from apps.master.models import Dosen, Kelas, Mahasiswa, SemesterAkademik
from apps.notifikasi.models import Notifikasi
from apps.pengumuman.models import Pengumuman

from . import analitik, queries


def _pengumuman_terbaru(jumlah: int = 3):
    return Pengumuman.objects.tayang().filter(lingkup=Pengumuman.Lingkup.JURUSAN)[:jumlah]


@login_required
def home(request):
    """Home ringkasan setelah login. Isinya berbeda per peran."""
    akun = request.user
    semester = SemesterAkademik.aktif()
    sem_krs = krs_svc.semester_krs()
    konteks = {"semester": semester, "pengumuman": _pengumuman_terbaru(), "sem_krs": sem_krs,
               "krs_terbuka": krs_svc.periode_terbuka(sem_krs)}
    hari_ini = timezone.localdate().isoweekday()  # 1 = Senin

    if akun.peran == akun.Peran.MAHASISWA:
        mhs = akun.mahasiswa
        konteks["ringkasan"] = queries.ringkasan_mahasiswa(mhs.id)
        ips = queries.ips_per_semester(mhs.id)
        konteks["ips_terakhir"] = ips[-1] if ips else None
        if len(ips) > 1 and ips[-1]["ips"] is not None and ips[-2]["ips"] is not None:
            konteks["ips_delta"] = ips[-1]["ips"] - ips[-2]["ips"]
        if semester:
            konteks["registrasi"] = queries.status_registrasi(mhs.id, semester.id)
            konteks["peringatan_hadir"] = analitik.peringatan_hadir(mhs.id, semester.id, hanya_bermasalah=True)
            konteks["tracker"] = deadline_tracker(mhs.id, semester.id, batas=5)
            konteks["sks_krs"] = KrsDetail.objects.filter(krs__mahasiswa=mhs, krs__semester=semester).aggregate(
                total=Sum("kelas__mata_kuliah__sks")
            )["total"]
            konteks["kelas_hari_ini"] = (
                KrsDetail.objects.filter(
                    krs__mahasiswa=mhs, krs__semester=semester, krs__status=Krs.Status.DISETUJUI, kelas__hari=hari_ini
                )
                .select_related("kelas__mata_kuliah")
                .order_by("kelas__jam_mulai")
            )
        if sem_krs and (not semester or sem_krs.pk != semester.pk):
            konteks["krs_berikut"] = Krs.objects.filter(mahasiswa=mhs, semester=sem_krs).first()
        # Notifikasi terbaru (mis. pengingat dari dosen). Yang tampil di Home dianggap sudah dibaca.
        notif = list(Notifikasi.objects.filter(akun=akun)[:4])
        konteks["notifikasi"] = notif
        belum = [n.pk for n in notif if n.dibaca_at is None]
        if belum:
            Notifikasi.objects.filter(pk__in=belum).update(dibaca_at=timezone.now())
        return render(request, "core/home_mahasiswa.html", konteks)

    if akun.peran == akun.Peran.DOSEN:
        dosen = akun.dosen
        if semester:
            kelas = Kelas.objects.filter(semester=semester, pengampu__dosen=dosen).select_related("mata_kuliah")
            konteks["kelas_diampu"] = list(kelas.order_by("hari", "jam_mulai"))
            konteks["kelas_hari_ini"] = [k for k in konteks["kelas_diampu"] if k.hari == hari_ini]
        if sem_krs:
            konteks["krs_menunggu"] = Krs.objects.filter(
                semester=sem_krs, mahasiswa__dosen_wali=dosen, status=Krs.Status.DIAJUKAN
            ).count()
        konteks["jumlah_bimbingan"] = dosen.mahasiswa_bimbingan.filter(status="AKTIF").count()
        konteks["is_kaprodi"] = akun.is_kaprodi
        return render(request, "core/home_dosen.html", konteks)

    # Superadmin: pengelola web (tugas admin akademik + keuangan). Ringkasan + pintu ke panel admin.
    if semester:
        konteks["tagihan_belum_lunas"] = TagihanUKT.objects.filter(semester=semester).exclude(
            status=TagihanUKT.Status.LUNAS
        ).count()
    if sem_krs:
        konteks["krs_diajukan"] = Krs.objects.filter(semester=sem_krs, status=Krs.Status.DIAJUKAN).count()
        konteks["krs_disetujui"] = Krs.objects.filter(semester=sem_krs, status=Krs.Status.DISETUJUI).count()
        konteks["tagihan_krs_belum"] = TagihanUKT.objects.filter(semester=sem_krs).exclude(
            status=TagihanUKT.Status.LUNAS).count()
    konteks["jumlah_mahasiswa"] = Mahasiswa.objects.filter(status=Mahasiswa.Status.AKTIF).count()
    konteks["jumlah_dosen"] = Dosen.objects.filter(is_aktif=True).count()
    sekarang = timezone.now()
    konteks["akun_terkunci"] = Akun.objects.filter(terkunci_sampai__gt=sekarang).count()
    konteks["ip_diblokir"] = BlokirIp.objects.filter(diblokir_sampai__gt=sekarang).count()
    return render(request, "core/home_superadmin.html", konteks)
