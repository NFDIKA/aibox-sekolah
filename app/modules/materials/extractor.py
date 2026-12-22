"""Mengambil teks dari PDF dan Word beserta lokasinya."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.core.errors import AppError

MIN_TEXT_LENGTH = 100
INTRO_LOCATION = "Bagian awal"
HEADING_STYLES = ("Heading", "Title")


@dataclass(frozen=True)
class Section:
    location: str
    text: str


def extract_sections(path: Path) -> list[Section]:
    extractor = EXTRACTORS.get(path.suffix.lower())
    if extractor is None:
        raise AppError("Format file harus PDF atau Word (.docx).")
    sections = [section for section in extractor(path) if section.text.strip()]
    if sum(len(section.text) for section in sections) < MIN_TEXT_LENGTH:
        raise AppError("Teks tidak ditemukan. Jika file ini hasil scan, ubah dulu menjadi teks dengan OCR.")
    return sections


def _extract_pdf(path: Path) -> list[Section]:
    try:
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(""):
            raise AppError("PDF ini terkunci password. Unggah versi tanpa password.")
        return [
            Section(f"Halaman {number}", page.extract_text() or "") for number, page in enumerate(reader.pages, start=1)
        ]
    except PyPdfError as error:
        raise AppError("PDF tidak bisa dibaca. File mungkin rusak.") from error


def _extract_docx(path: Path) -> list[Section]:
    """Word tidak menyimpan nomor halaman, jadi lokasinya memakai judul bagian."""
    try:
        document = Document(str(path))
    except (PackageNotFoundError, BadZipFile, KeyError, ValueError) as error:
        raise AppError("File Word tidak bisa dibaca. File mungkin rusak.") from error

    sections: list[Section] = []
    location, lines = INTRO_LOCATION, []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            lines.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows)
        elif block.style is not None and block.style.name.startswith(HEADING_STYLES) and block.text.strip():
            sections.append(Section(location, "\n".join(lines)))
            location, lines = block.text.strip()[:150], []
        else:
            lines.append(block.text)
    sections.append(Section(location, "\n".join(lines)))
    return sections


EXTRACTORS: dict[str, Callable[[Path], list[Section]]] = {".pdf": _extract_pdf, ".docx": _extract_docx}
