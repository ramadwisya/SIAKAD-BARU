"""Hasil studi (KHS, transkrip) dan keuangan mahasiswa (tagihan UKT, riwayat bayar).

Sumber data: view v_khs, v_khs_semester (label tren), v_transkrip, v_status_registrasi (sql/mysql/03 & 09).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db import connection
from django.utils import timezone

from apps.keuangan.models import TagihanUKT

BATAS_AMAN_IPK = Decimal("3.00")  # di bawah ini: peringatan (zona aman IPK)

LABEL_TREN = {
    "NAIK": ("Naik", "good", "▲"),
    "STABIL": ("Stabil", "", "■"),
    "TURUN": ("Turun", "critical", "▼"),
    "AWAL": ("Semester pertama", "", "•"),
    "BERJALAN": ("Berjalan", "aksen", "…"),
}


def _rows(sql: str, params: list[Any]) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        kolom = [c[0] for c in cursor.description]
        return [dict(zip(kolom, r)) for r in cursor.fetchall()]


def khs(mahasiswa_id: int) -> list[dict[str, Any]]:
    """KHS per semester (terbaru di atas): daftar mata kuliah + IPS, IPK berjalan, perubahan, label tren."""
    mk = _rows("SELECT * FROM v_khs WHERE mahasiswa_id = %s ORDER BY semester_kode, mk_kode", [mahasiswa_id])
    ringkas = {r["semester_kode"]: r for r in _rows(
        "SELECT * FROM v_khs_semester WHERE mahasiswa_id = %s ORDER BY semester_kode", [mahasiswa_id])}
    semester: dict[str, dict[str, Any]] = {}
    for b in mk:
        s = semester.setdefault(b["semester_kode"], {
            "kode": b["semester_kode"], "tahun_ajaran": b["tahun_ajaran"], "jenis": b["jenis_semester"],
            "mk": [], "sks": 0, "mutu": Decimal(0),
        })
        s["mk"].append(b)
        s["sks"] += b["sks"]
        s["mutu"] += b["mutu"] or 0
    hasil = []
    for kode, s in semester.items():
        r = ringkas.get(kode)
        s["ips"] = r["ips"] if r else None
        s["ipk"] = r["ipk_berjalan"] if r else None
        s["perubahan"] = r["perubahan"] if r else None
        s["semester_ke"] = r["semester_ke"] if r else None
        kunci = r["label_tren"] if r else "BERJALAN"
        s["label"], s["warna"], s["panah"] = LABEL_TREN[kunci]
        s["label_kode"] = kunci
        s["lengkap"] = all(m["huruf"] for m in s["mk"])
        hasil.append(s)
    return list(reversed(hasil))


def transkrip(mahasiswa_id: int) -> dict[str, Any]:
    """Transkrip: nilai terbaik per mata kuliah (v_transkrip), dikelompokkan per semester ditempuh."""
    baris = _rows(
        """
        SELECT t.*, ROUND(t.bobot * t.sks, 2) AS mutu
        FROM v_transkrip t
        WHERE t.mahasiswa_id = %s
        ORDER BY t.semester_kode, t.mk_kode
        """,
        [mahasiswa_id],
    )
    sks = sum(b["sks"] for b in baris)
    mutu = sum((b["mutu"] or 0) for b in baris)
    return {
        "baris": baris,
        "sks": sks,
        "sks_lulus": sum(b["sks"] for b in baris if b["lulus"]),
        "mutu": mutu,
        "ipk": (Decimal(mutu) / sks).quantize(Decimal("0.01")) if sks else None,
    }


def keuangan(mahasiswa_id: int) -> list[dict[str, Any]]:
    """Semua tagihan UKT (terbaru di atas) + pembayaran + boleh cetak bukti registrasi (BR-21)."""
    status = {r["semester_id"]: r for r in _rows(
        "SELECT semester_id, status_krs, boleh_cetak_bukti FROM v_status_registrasi WHERE mahasiswa_id = %s",
        [mahasiswa_id])}
    tagihan = (TagihanUKT.objects.filter(mahasiswa_id=mahasiswa_id).select_related("semester")
               .prefetch_related("pembayaran").order_by("-semester__kode"))
    hasil = []
    for t in tagihan:
        dibayar = sum((p.jumlah for p in t.pembayaran.all()), Decimal(0))
        r = status.get(t.semester_id, {})
        hasil.append({
            "t": t, "dibayar": dibayar, "sisa": max(Decimal(0), t.nominal - dibayar),
            "pembayaran": sorted(t.pembayaran.all(), key=lambda p: p.dibayar_at),
            "status_krs": r.get("status_krs"),
            "boleh_cetak": bool(r.get("boleh_cetak_bukti")),
        })
    return hasil


def label_semester(kode: str, jenis: str | None = None) -> str:
    """20251 -> '2025 (Ganjil)', 20252 -> '2025 (Genap)'. Tahun diambil dari 4 digit awal kode semester."""
    jenis = (jenis or {"1": "GANJIL", "2": "GENAP", "3": "ANTARA"}.get(kode[-1:], "")).title()
    return f"{kode[:4]} ({jenis})"


def zona(nilai: Decimal | None) -> str | None:
    if nilai is None:
        return None
    return "AMAN" if Decimal(nilai) >= BATAS_AMAN_IPK else "PERINGATAN"


def riwayat_ipk(mahasiswa_id: int) -> list[dict[str, Any]]:
    """IPS dan IPK berjalan per semester (v_khs_semester) + label semester + zona aman IPK >= 3,00."""
    baris = _rows("SELECT * FROM v_khs_semester WHERE mahasiswa_id = %s ORDER BY semester_kode", [mahasiswa_id])
    for b in baris:
        b["label"] = label_semester(b["semester_kode"], b["jenis"])
        b["zona_ipk"] = zona(b["ipk_berjalan"])
        b["zona_ips"] = zona(b["ips"])
        b["tren"] = LABEL_TREN[b["label_tren"]]
    return baris


WARNA_TREN = {"NAIK": "#0d8375", "TURUN": "#c2571a", "STABIL": "#5f6b6b"}
WARNA_GARIS = "#1f2626"   # garis dan titik IPS
WARNA_BAWAH = "#c62828"   # titik IPS di bawah zona aman 3,00


def tren_linier(nilai: list[float | None], ambang: float = 0.05) -> dict[str, Any] | None:
    """Arah tren dengan regresi linier (kuadrat terkecil) atas nilai per semester.

    Kemiringan >= +0,05 per semester = NAIK, <= -0,05 = TURUN, di antaranya STABIL.
    Mengembalikan juga nilai garis regresi di titik awal dan akhir untuk menggambar panah tren.
    """
    titik = [(i, float(v)) for i, v in enumerate(nilai) if v is not None]
    if len(titik) < 2:
        return None
    n = len(titik)
    rx = sum(i for i, _ in titik) / n
    ry = sum(v for _, v in titik) / n
    var = sum((i - rx) ** 2 for i, _ in titik)
    miring = sum((i - rx) * (v - ry) for i, v in titik) / var if var else 0.0
    i0, i1 = titik[0][0], titik[-1][0]
    arah = "NAIK" if miring >= ambang else "TURUN" if miring <= -ambang else "STABIL"
    return {"arah": arah, "miring": round(miring, 3), "warna": WARNA_TREN[arah],
            "i0": i0, "i1": i1, "v0": round(ry + miring * (i0 - rx), 3), "v1": round(ry + miring * (i1 - rx), 3)}


def skala_ipk(data: list[float | None]) -> dict[str, Any]:
    """Sumbu Y menyesuaikan data (mis. 2,0-4,0) agar naik-turun dan panah tren terlihat jelas.

    Batas zona aman 3,00 selalu ikut terlihat. Pita latar bergantian tiap 0,5.
    """
    ada = [v for v in data if v is not None] + [float(BATAS_AMAN_IPK)]
    bawah = max(0.0, int((min(ada) - 0.25) * 2) / 2)
    bawah = min(bawah, 3.0)
    ticks = [round(bawah + 0.5 * i, 1) for i in range(int((4 - bawah) / 0.5) + 1)]
    pita = [[ticks[i], ticks[i + 1]] for i in range(0, len(ticks) - 1, 2)]
    return {"min": bawah, "max": 4, "ticks": ticks, "pita": pita}


def grafik_ipk(baris: list[dict[str, Any]], kolom: str = "ips") -> dict[str, Any] | None:
    """Konfigurasi line chart polos (static/js/grafik.js, gaya "polos"): satu garis, tiap titik = IPS satu
    semester, latar panel abu-abu dengan kisi putih, garis batas zona aman 3,00. Titik di bawah 3,00 merah.
    """
    if not baris:
        return None
    data = [float(b[kolom]) if b[kolom] is not None else None for b in baris]
    sk = skala_ipk(data)
    nama = "IPS" if kolom == "ips" else "IPK"
    return {
        "label": f"Grafik garis {nama} per semester, satu titik per semester, dengan garis batas zona aman 3,00. "
                 "Data lengkap ada di tabel di bawahnya.",
        "x": [b["label"] for b in baris],
        "min": sk["min"], "max": sk["max"], "ticks": sk["ticks"], "satuan": "", "desimal": 2,
        "ambang": float(BATAS_AMAN_IPK), "ambangLabel": "zona aman 3,00",
        "gaya": "polos",
        "seri": [{"nama": nama, "data": data, "warna": WARNA_GARIS, "warnaBawah": WARNA_BAWAH}],
        "tip": [f"{b['label']} · {b['sks_diambil']} SKS" for b in baris],
        "catatan": ["Aman (≥ 3,00)" if v is not None and v >= float(BATAS_AMAN_IPK) else "Di bawah zona aman 3,00"
                    for v in data],
    }


def svg_ipk(baris: list[dict[str, Any]], lebar: int = 640, tinggi: int = 280) -> dict[str, Any]:
    """Line chart IPS untuk versi cetak: SVG statis (tanpa JavaScript) agar ikut tercetak / tersimpan PDF.

    Gaya sama dengan dashboard: panel abu-abu, kisi putih, satu titik per semester, garis batas 3,00.
    """
    kiri, kanan, atas, bawah = 44, 46, 14, 34
    n = len(baris)
    data = [float(b["ips"]) if b["ips"] is not None else None for b in baris]
    sk = skala_ipk(data)
    rentang = sk["max"] - sk["min"]
    lx = lambda i: kiri + (i * (lebar - kiri - kanan) / (n - 1) if n > 1 else (lebar - kiri - kanan) / 2)  # noqa: E731
    ly = lambda v: atas + (1 - (float(v) - sk["min"]) / rentang) * (tinggi - atas - bawah)  # noqa: E731
    titik = [{"x": round(lx(i), 1), "y": round(ly(v), 1), "v": baris[i]["ips"],
              "warna": WARNA_GARIS if v >= float(BATAS_AMAN_IPK) else WARNA_BAWAH}
             for i, v in enumerate(data) if v is not None]
    minor = [round(t + 0.25, 2) for t in sk["ticks"][:-1]]
    return {
        "lebar": lebar, "tinggi": tinggi, "kiri": kiri, "kanan": lebar - kanan, "atas": atas, "bawah_y": tinggi - bawah,
        "lebar_plot": lebar - kiri - kanan, "tinggi_plot": tinggi - atas - bawah,
        "ticks": [{"v": f"{t:.1f}".replace(".", ","), "y": round(ly(t), 1)} for t in sk["ticks"]],
        "minor": [round(ly(t), 1) for t in minor],
        "ambang_y": round(ly(BATAS_AMAN_IPK), 1),
        "label_x": [{"x": round(lx(i), 1), "teks": b["label"]} for i, b in enumerate(baris)],
        "label_y": tinggi - 12,
        "titik": titik, "warna": WARNA_GARIS, "tren": tren_linier(data),
        "path": " ".join(f"{'M' if i == 0 else 'L'}{t['x']} {t['y']}" for i, t in enumerate(titik)),
    }


def nilai_tugas(mahasiswa_id: int, semester_kode: str) -> list[dict[str, Any]]:
    """Rekap nilai tugas satu semester per mata kuliah (KRS disetujui): nilai, status, catatan dosen.

    Rata-rata dihitung seperti sp_rekap_nilai_tugas: tugas lewat tenggat yang tidak dikumpulkan = 0.
    """
    from apps.akademik.models import PengumpulanTugas, Tugas

    from .models import KrsDetail

    detail = (KrsDetail.objects.filter(krs__mahasiswa_id=mahasiswa_id, krs__semester__kode=semester_kode,
                                       krs__status="DISETUJUI")
              .select_related("kelas__mata_kuliah").order_by("kelas__mata_kuliah__kode"))
    kelas_ids = [d.kelas_id for d in detail]
    tugas = list(Tugas.objects.filter(kelas_id__in=kelas_ids).order_by("tenggat"))
    kumpul = {p.tugas_id: p for p in PengumpulanTugas.objects.filter(mahasiswa_id=mahasiswa_id, tugas__in=tugas)}
    sekarang = timezone.now()
    hasil = []
    for d in detail:
        daftar = []
        for t in (t for t in tugas if t.kelas_id == d.kelas_id):
            p = kumpul.get(t.pk)
            if p:
                status = "Terlambat" if p.terlambat else "Dikumpulkan"
            else:
                status = "Tidak dikumpulkan" if t.tenggat <= sekarang else "Belum dikumpulkan"
            daftar.append({"t": t, "p": p, "status": status, "nilai": p.nilai if p else None,
                           "catatan": p.catatan_dosen if p else "", "lewat": t.tenggat <= sekarang})
        lewat = [x for x in daftar if x["lewat"]]
        rata = (sum((x["nilai"] or Decimal(0)) for x in lewat) / len(lewat)).quantize(Decimal("0.01")) if lewat else None
        hasil.append({"mk_kode": d.kelas.mata_kuliah.kode, "mk_nama": d.kelas.mata_kuliah.nama,
                      "kode_kelas": d.kelas.kode_kelas, "tugas": daftar, "rata": rata})
    return hasil
