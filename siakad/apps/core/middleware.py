"""Memberi tahu database siapa pengguna aplikasi yang sedang bertindak.

Trigger audit di MySQL membaca variabel sesi @app_user, sehingga kolom audit_log.oleh berisi
NPM/NIP pengguna, bukan sekadar user database.
"""
from django.db import connection


class PenggunaDatabaseMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if connection.vendor == "mysql":
            user = getattr(request, "user", None)
            nama = user.get_username() if user is not None and user.is_authenticated else None
            with connection.cursor() as cursor:
                cursor.execute("SET @app_user = %s", [nama])
        return self.get_response(request)
