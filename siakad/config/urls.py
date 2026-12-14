from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "SIAKAD Sains Data - Panel Admin"
admin.site.site_title = "SIAKAD Admin"
admin.site.index_title = "Kelola data"

urlpatterns = [
    path("", include("apps.pengumuman.urls")),
    path("akun/", include("apps.akun.urls")),
    path("home/", include("apps.core.urls")),
    path("akademik/", include("apps.akademik.urls")),
    path("administrasi/", include("apps.administrasi.urls")),
    path("notifikasi/", include("apps.notifikasi.urls")),
    path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
