from django.apps import AppConfig


class DbObjectsConfig(AppConfig):
    """Tidak punya model. Hanya berisi migration yang memasang objek SQL dari folder sql/mysql."""

    name = "apps.dbobjects"
    label = "dbobjects"
    verbose_name = "Objek database"
