from django.urls import path

from . import views

app_name = "akademik"

urlpatterns = [
    path("", views.beranda, name="beranda"),
    path("kelas/buat/", views.kelas_buat, name="kelas_buat"),
    path("kelas/<int:pk>/", views.kelas, name="kelas"),
    path("kelas/<int:pk>/ubah/", views.kelas_ubah, name="kelas_ubah"),
    path("kelas/<int:pk>/hapus/", views.kelas_hapus, name="kelas_hapus"),
    path("kelas/<int:pk>/presensi/<int:ke>/simpan/", views.presensi_simpan, name="presensi_simpan"),
    path("kelas/<int:pk>/topik/tambah/", views.topik_tambah, name="topik_tambah"),
    path("kelas/<int:pk>/materi/tambah/", views.materi_tambah, name="materi_tambah"),
    path("kelas/<int:pk>/materi/<int:materi_id>/hapus/", views.materi_hapus, name="materi_hapus"),
    path("kelas/<int:pk>/materi/<int:materi_id>/unduh/", views.materi_unduh, name="materi_unduh"),
    path("kelas/<int:pk>/tugas/tambah/", views.tugas_tambah, name="tugas_tambah"),
    path("kelas/<int:pk>/tugas/rekap/", views.tugas_rekap, name="tugas_rekap"),
    # Tautan /akademik/tugas/<id>/ juga dibuat oleh sp_notifikasi_tugas (notifikasi + email): jangan diubah.
    path("tugas/<int:tugas_id>/", views.tugas_detail, name="tugas_detail"),
    path("tugas/<int:tugas_id>/kumpul/", views.tugas_kumpul, name="tugas_kumpul"),
    path("tugas/<int:tugas_id>/nilai/", views.tugas_nilai, name="tugas_nilai"),
    path("tugas/<int:tugas_id>/hapus/", views.tugas_hapus, name="tugas_hapus"),
    path("tugas/<int:tugas_id>/lampiran/", views.tugas_lampiran, name="tugas_lampiran"),
    path("pengumpulan/<int:pengumpulan_id>/unduh/", views.pengumpulan_unduh, name="pengumpulan_unduh"),
    path("kelas/<int:pk>/<slug:tab>/", views.kelas, name="kelas_tab"),
]
