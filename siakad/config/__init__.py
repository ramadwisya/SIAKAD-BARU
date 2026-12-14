"""Paket konfigurasi SIAKAD.

Driver MySQL yang dipakai adalah PyMySQL (murni Python), sehingga tidak perlu compiler
atau header MySQL saat build — penting untuk Vercel. Bila mysqlclient sudah terpasang
di komputer lokal, mysqlclient tetap dipakai lebih dulu.
"""
try:
    import MySQLdb  # noqa: F401  (mysqlclient)
except ImportError:  # pragma: no cover - jalur yang dipakai di Vercel
    try:
        import pymysql

        # Django 5.2 memeriksa versi mysqlclient; PyMySQL perlu "menyamar" sebagai versi yang didukung.
        pymysql.version_info = (2, 2, 1, "final", 0)
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
