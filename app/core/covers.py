"""Sampul buku setiap mapel: warna dan motif yang tetap sama di semua halaman."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Cover:
    color: str  # cukup gelap untuk tulisan putih
    motif: str  # nama file di static/img/motif-*.svg


COVERS = (
    Cover("#17704A", "ombak"),
    Cover("#34389B", "gigi"),
    Cover("#B0372A", "kembang"),
    Cover("#0C6480", "wajik"),
    Cover("#6B4A1F", "gigi"),
    Cover("#7A2D6B", "ombak"),
    Cover("#3F5A14", "wajik"),
    Cover("#8A3512", "kembang"),
)


def cover_for(subject_id: int) -> Cover:
    return COVERS[(subject_id - 1) % len(COVERS)]
