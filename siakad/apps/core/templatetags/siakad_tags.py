"""Filter template khusus SIAKAD."""
import re

from django import template

register = template.Library()

# Palet mata kuliah (selaras tosca-kuning), sama dengan prototipe.
PALET_MK = ["#1aa898", "#0d8375", "#b8870a", "#13756a", "#0f8fa0", "#2f8f4e", "#9c7208", "#0e6f7d"]


@register.filter
def warna_mk(kode) -> str:
    """Warna tetap untuk satu kode mata kuliah, dipakai di kartu, banner, dan titik penanda."""
    angka = re.sub(r"\D", "", str(kode or ""))
    return PALET_MK[int(angka or 0) % len(PALET_MK)]
