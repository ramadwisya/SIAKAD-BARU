from django.db import models


class AuditLog(models.Model):
    """Diisi oleh trigger database (lihat sql/mysql/03_trigger.sql), bukan oleh kode aplikasi."""

    tabel = models.CharField(max_length=64)
    record_id = models.CharField(max_length=64)
    aksi = models.CharField(max_length=10)
    data_lama = models.JSONField(null=True, blank=True)
    data_baru = models.JSONField(null=True, blank=True)
    oleh = models.CharField(max_length=100, null=True, blank=True)
    waktu = models.DateTimeField()

    class Meta:
        db_table = "audit_log"
        ordering = ["-waktu"]
        verbose_name = "audit log"
        verbose_name_plural = "audit log"
        indexes = [models.Index(fields=["tabel", "record_id"], name="ix_audit_record")]

    def __str__(self) -> str:
        return f"{self.waktu:%Y-%m-%d %H:%M} {self.aksi} {self.tabel}#{self.record_id}"
