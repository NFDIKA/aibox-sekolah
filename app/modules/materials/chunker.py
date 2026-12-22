"""Memotong teks modul menjadi bagian kecil tanpa memutus kalimat."""

import re
from dataclasses import dataclass

from app.modules.materials.extractor import Section

MAX_CHUNK_CHARS = 900
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Chunk:
    location: str
    content: str


def split_sections(sections: list[Section]) -> list[Chunk]:
    return [Chunk(section.location, content) for section in sections for content in _split_text(section.text)]


def _split_text(text: str) -> list[str]:
    """Kalimat terakhir diulang di potongan berikutnya agar konteks tidak terputus."""
    chunks: list[str] = []
    current: list[str] = []
    for sentence in _sentences(text):
        if current and _length(current) + len(sentence) > MAX_CHUNK_CHARS:
            chunks.append(" ".join(current))
            overlap = current[-1]
            fits = len(overlap) + len(sentence) <= MAX_CHUNK_CHARS
            current = [overlap] if fits and len(current) > 1 else []
        current.append(sentence)
    if current:
        chunks.append(" ".join(current))
    return chunks


def _sentences(text: str) -> list[str]:
    normalized = " ".join(text.split())
    sentences = [part for part in SENTENCE_END.split(normalized) if part]
    return [piece for sentence in sentences for piece in _split_long(sentence)]


def _split_long(sentence: str) -> list[str]:
    """Tabel atau daftar tanpa titik dipotong pada spasi."""
    pieces = []
    while len(sentence) > MAX_CHUNK_CHARS:
        cut = sentence.rfind(" ", 0, MAX_CHUNK_CHARS)
        cut = cut if cut > 0 else MAX_CHUNK_CHARS
        pieces.append(sentence[:cut])
        sentence = sentence[cut:].strip()
    return [*pieces, sentence]


def _length(parts: list[str]) -> int:
    return sum(len(part) + 1 for part in parts)
