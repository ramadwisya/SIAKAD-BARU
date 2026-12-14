from django.urls import path

from . import views

app_name = "akun"

urlpatterns = [
    path("masuk/", views.masuk, name="masuk"),
    path("keluar/", views.keluar, name="keluar"),
    path("lupa-password/", views.mulai, {"tujuan": "RESET"}, name="lupa_password"),
    path("lupa-password/verifikasi/", views.verifikasi, {"tujuan": "RESET"}, name="lupa_password_verifikasi"),
]
