"""Paket konfigurasi SIAKAD.

Driver MySQL utama adalah mysqlclient. Bila mysqlclient gagal dipasang (biasanya di Windows),
PyMySQL dipakai sebagai cadangan secara otomatis.
"""
try:
    import MySQLdb  # noqa: F401  (mysqlclient)
except ImportError:  # pragma: no cover - hanya jalur cadangan
    try:
        import pymysql

        # Django 5.2 memeriksa versi mysqlclient; PyMySQL perlu "menyamar" sebagai versi yang didukung.
        pymysql.version_info = (2, 2, 1, "final", 0)
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
