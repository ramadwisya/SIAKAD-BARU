from django.urls import path

from . import views

app_name = "administrasi"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("presensi/", views.presensi, name="presensi"),
    path("progres/", views.progres, name="progres"),
    path("perwalian/", views.perwalian, name="perwalian"),
    # Tautan /administrasi/perwalian/krs/<id>/ dan /administrasi/krs/ juga dibuat sp_ajukan_krs / sp_putuskan_krs.
    path("perwalian/krs/<int:krs_id>/", views.perwalian_krs, name="perwalian_krs"),
    path("perwalian/krs/<int:krs_id>/putuskan/", views.perwalian_putuskan, name="perwalian_putuskan"),
    path("krs/", views.krs, name="krs"),
    path("krs/ajukan/", views.krs_ajukan, name="krs_ajukan"),
    path("krs/<int:krs_id>/tarik/", views.krs_tarik, name="krs_tarik"),
    path("krs/<int:krs_id>/cetak/", views.krs_cetak, name="krs_cetak"),
    path("hasil-studi/", views.hasil_studi, name="hasil_studi"),
    path("hasil-studi/transkrip/", views.transkrip_cetak, name="transkrip_cetak"),
    path("hasil-studi/ipk/cetak/", views.cetak_ipk, name="cetak_ipk"),
    path("hasil-studi/<str:kode>/khs/cetak/", views.cetak_khs, name="cetak_khs"),
    path("hasil-studi/<str:kode>/tugas/cetak/", views.cetak_nilai_tugas, name="cetak_nilai_tugas"),
    path("keuangan/", views.keuangan, name="keuangan"),
    path("keuangan/<int:tagihan_id>/bukti/", views.bukti_registrasi, name="bukti_registrasi"),
    path("periode-krs/", views.periode_krs, name="periode_krs"),
    path("<slug:fitur>/", views.segera, name="segera"),
]
