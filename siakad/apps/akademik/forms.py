from __future__ import annotations

from datetime import timedelta

from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.master.models import Dosen, Kelas, MataKuliah, SemesterAkademik

from .models import (EKSTENSI_MATERI, EKSTENSI_TUGAS, UKURAN_MAKS_MATERI_MB, UKURAN_MAKS_TUGAS_MB, Materi,
                     PengumpulanTugas, Topik, Tugas)


class TopikForm(forms.ModelForm):
    class Meta:
        model = Topik
        fields = ["judul"]
        labels = {"judul": "Judul topik"}
        widgets = {"judul": forms.TextInput(attrs={"placeholder": "mis. Minggu 3 - Indexing dan EXPLAIN"})}


class MateriForm(forms.ModelForm):
    class Meta:
        model = Materi
        fields = ["topik", "judul", "tipe", "file", "url"]
        labels = {"topik": "Topik", "judul": "Judul materi", "tipe": "Jenis", "file": "File", "url": "Tautan"}
        help_texts = {
            "file": f"Maks. {UKURAN_MAKS_MATERI_MB} MB. Format: {', '.join(EKSTENSI_MATERI)}.",
            "url": "Untuk video, slide online, atau folder Drive. Harus diawali https://",
        }

    def __init__(self, *args, kelas=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Dosen hanya bisa memilih topik di kelasnya sendiri (cegah id topik kelas lain dikirim lewat form).
        self.fields["topik"].queryset = Topik.objects.filter(kelas=kelas) if kelas else Topik.objects.none()
        self.fields["topik"].empty_label = None
        self.fields["tipe"].choices = Materi.Tipe.choices  # tanpa pilihan kosong "---------"
        self.fields["tipe"].initial = Materi.Tipe.FILE
        self.fields["file"].required = False
        self.fields["url"].required = False

    def clean_file(self):
        f = self.cleaned_data.get("file")
        if f and f.size > UKURAN_MAKS_MATERI_MB * 1024 * 1024:
            raise forms.ValidationError(f"Ukuran file maksimal {UKURAN_MAKS_MATERI_MB} MB.")
        return f

    def clean_url(self):
        url = self.cleaned_data.get("url", "")
        if url and not url.lower().startswith("https://"):
            raise forms.ValidationError("Gunakan tautan https:// agar aman.")
        return url

    def clean(self):
        data = super().clean()
        tipe = data.get("tipe")
        if tipe == Materi.Tipe.FILE:
            if not data.get("file"):
                self.add_error("file", "Pilih file yang akan diunggah.")
            data["url"] = ""
        elif tipe == Materi.Tipe.LINK:
            if not data.get("url"):
                self.add_error("url", "Isi tautan materi.")
            data["file"] = None
        return data


def _cek_ukuran(f, maks_mb: int):
    if f and getattr(f, "size", 0) > maks_mb * 1024 * 1024:
        raise forms.ValidationError(f"Ukuran file maksimal {maks_mb} MB.")
    return f


class TugasForm(forms.ModelForm):
    """Tenggat diisi dalam WIB (TIME_ZONE Asia/Jakarta); Django menyimpannya sebagai UTC."""

    class Meta:
        model = Tugas
        fields = ["judul", "deskripsi", "tenggat", "terima_terlambat", "lampiran"]
        labels = {"judul": "Judul tugas", "deskripsi": "Instruksi", "tenggat": "Tenggat (WIB)",
                  "terima_terlambat": "Terima pengumpulan setelah tenggat (ditandai Terlambat)",
                  "lampiran": "Lampiran soal (opsional)"}
        help_texts = {"lampiran": f"Maks. {UKURAN_MAKS_TUGAS_MB} MB. Format: {', '.join(EKSTENSI_TUGAS)}."}
        widgets = {
            "judul": forms.TextInput(attrs={"placeholder": "mis. Laporan Sementara 4: JSON di MySQL"}),
            "deskripsi": forms.Textarea(attrs={"rows": 4}),
            "tenggat": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tenggat"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]

    def clean_tenggat(self):
        tenggat = self.cleaned_data["tenggat"]
        if tenggat <= timezone.now() + timedelta(hours=1):
            raise forms.ValidationError("Tenggat minimal 1 jam dari sekarang.")
        return tenggat

    def clean_lampiran(self):
        return _cek_ukuran(self.cleaned_data.get("lampiran"), UKURAN_MAKS_TUGAS_MB)


class PengumpulanForm(forms.ModelForm):
    class Meta:
        model = PengumpulanTugas
        fields = ["file", "catatan"]
        labels = {"file": "File jawaban", "catatan": "Catatan untuk dosen (opsional)"}
        help_texts = {"file": f"Maks. {UKURAN_MAKS_TUGAS_MB} MB. Format: {', '.join(EKSTENSI_TUGAS)}."}
        widgets = {"catatan": forms.Textarea(attrs={"rows": 2})}

    def clean_file(self):
        return _cek_ukuran(self.cleaned_data.get("file"), UKURAN_MAKS_TUGAS_MB)


# ---------------------------------------------------------------- kelas (dibuka dosen pengampu)
class KelasForm(forms.ModelForm):
    """Dosen membuka/mengubah kelas yang ia ampu (proposal 2.2.3: "Dosen Pengampu membuat kelas baru").

    Semester hanya boleh semester aktif atau semester KRS berikutnya. Mata kuliah dibatasi ke kurikulum
    prodi dosen + MKU. Setelah ada peserta, mata kuliah dan semester dikunci (KRS mahasiswa merujuk kelas ini).
    """

    KUOTA_MAKS = 200

    class Meta:
        model = Kelas
        fields = ["semester", "mata_kuliah", "kode_kelas", "hari", "jam_mulai", "jam_selesai", "ruang", "kuota"]
        labels = {"semester": "Semester", "mata_kuliah": "Mata kuliah", "kode_kelas": "Kode kelas",
                  "hari": "Hari", "jam_mulai": "Jam mulai", "jam_selesai": "Jam selesai", "ruang": "Ruang",
                  "kuota": "Kuota mahasiswa"}
        help_texts = {"kode_kelas": "Huruf/angka kelas paralel, mis. A, B, atau P1.",
                      "ruang": "mis. GKB 2-301 atau Lab Data 1."}
        widgets = {
            "jam_mulai": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "jam_selesai": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "kode_kelas": forms.TextInput(attrs={"placeholder": "A", "maxlength": 10}),
            "ruang": forms.TextInput(attrs={"placeholder": "GKB 2-301"}),
        }

    def __init__(self, *args, dosen: Dosen, semester_pilihan: list[SemesterAkademik], jumlah_peserta: int = 0, **kwargs):
        super().__init__(*args, **kwargs)
        self.dosen = dosen
        self.jumlah_peserta = jumlah_peserta
        self.fields["semester"].queryset = SemesterAkademik.objects.filter(pk__in=[s.pk for s in semester_pilihan])
        self.fields["semester"].empty_label = None
        self.fields["mata_kuliah"].queryset = (MataKuliah.objects.filter(Q(prodi=dosen.prodi) | Q(prodi__isnull=True))
                                               .order_by("semester_paket", "nama"))
        self.fields["mata_kuliah"].label_from_instance = (
            lambda mk: f"Smt {mk.semester_paket} · {mk.kode} · {mk.nama} ({mk.sks} SKS)")
        self.fields["hari"].choices = Kelas.Hari.choices
        self.fields["ruang"].required = True
        if not self.instance.pk:
            self.fields["kuota"].initial = 40
        if jumlah_peserta:
            for nama in ("semester", "mata_kuliah"):
                self.fields[nama].disabled = True
                self.fields[nama].help_text = f"Terkunci: kelas sudah punya {jumlah_peserta} peserta KRS."

    def clean_kode_kelas(self):
        kode = self.cleaned_data["kode_kelas"].strip().upper()
        if not kode.replace("-", "").isalnum():
            raise forms.ValidationError("Gunakan huruf/angka saja, mis. A atau P1.")
        return kode

    def clean_ruang(self):
        return " ".join(self.cleaned_data["ruang"].split())

    def clean_kuota(self):
        kuota = self.cleaned_data["kuota"]
        if not 1 <= kuota <= self.KUOTA_MAKS:
            raise forms.ValidationError(f"Kuota 1–{self.KUOTA_MAKS} mahasiswa.")
        if kuota < self.jumlah_peserta:
            raise forms.ValidationError(f"Kuota tidak boleh di bawah jumlah peserta sekarang ({self.jumlah_peserta}).")
        return kuota

    def clean(self):
        data = super().clean()
        sem, mk, kode = data.get("semester"), data.get("mata_kuliah"), data.get("kode_kelas")
        hari, mulai, selesai, ruang = data.get("hari"), data.get("jam_mulai"), data.get("jam_selesai"), data.get("ruang")
        if mulai and selesai and selesai <= mulai:
            self.add_error("jam_selesai", "Jam selesai harus setelah jam mulai.")
            return data
        if not (sem and hari and mulai and selesai):
            return data
        lain = Kelas.objects.filter(semester=sem, hari=hari, jam_mulai__lt=selesai, jam_selesai__gt=mulai)
        if self.instance.pk:
            lain = lain.exclude(pk=self.instance.pk)
        if mk and kode and Kelas.objects.filter(semester=sem, mata_kuliah=mk, kode_kelas=kode).exclude(
                pk=self.instance.pk).exists():
            self.add_error("kode_kelas", f"Kelas {kode} untuk {mk.nama} di semester ini sudah ada. Pakai kode lain.")
        bentrok = lain.filter(pengampu__dosen=self.dosen).select_related("mata_kuliah").first()
        if bentrok:
            self.add_error("jam_mulai", f"Bentrok dengan kelas Anda: {bentrok} "
                                        f"({bentrok.jam_mulai:%H.%M}–{bentrok.jam_selesai:%H.%M}).")
        if ruang:
            dipakai = lain.filter(ruang__iexact=ruang).select_related("mata_kuliah").first()
            if dipakai:
                self.add_error("ruang", f"Ruang {ruang} sudah dipakai {dipakai} "
                                        f"({dipakai.jam_mulai:%H.%M}–{dipakai.jam_selesai:%H.%M}).")
        return data
