from django.urls import path

from . import views

app_name = "pengumuman"

urlpatterns = [
    path("", views.master_room, name="master_room"),
    path("pengumuman/<int:pk>/", views.detail, name="detail"),
    path("pengumuman/<int:pk>/lampiran/", views.lampiran, name="lampiran"),
]
