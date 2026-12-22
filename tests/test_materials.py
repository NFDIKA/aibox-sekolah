from io import BytesIO

import pytest
from docx import Document
from reportlab.pdfgen import canvas
from sqlalchemy import select

from app.core.errors import AppError
from app.modules.materials.chunker import MAX_CHUNK_CHARS, split_sections
from app.modules.materials.extractor import Section, extract_sections
from app.modules.materials.models import Material, MaterialChunk
from tests.conftest import PHOTOSYNTHESIS, Browser, make_docx


def make_pdf(pages: list[str]) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    for text in pages:
        pdf.drawString(50, 750, text)
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_pdf_menyimpan_nomor_halaman(tmp_path):
    path = tmp_path / "modul.pdf"
    path.write_bytes(make_pdf([PHOTOSYNTHESIS[0], PHOTOSYNTHESIS[1]]))
    assert [section.location for section in extract_sections(path)] == ["Halaman 1", "Halaman 2"]


def test_word_membaca_judul_dan_tabel(tmp_path):
    document = Document()
    document.add_heading("Hasil", level=1)
    document.add_paragraph("Penjelasan hasil fotosintesis pada tumbuhan hijau yang terkena cahaya matahari.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Glukosa", "Sumber energi untuk tumbuhan"
    path = tmp_path / "modul.docx"
    document.save(str(path))
    section = extract_sections(path)[0]
    assert section.location == "Hasil"
    assert "Glukosa | Sumber energi" in section.text


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("scan.pdf", make_pdf([""]), "OCR"),
        ("rusak.pdf", b"bukan pdf", "tidak bisa dibaca"),
        ("rusak.docx", b"bukan docx", "tidak bisa dibaca"),
    ],
)
def test_file_bermasalah_diberi_alasan(tmp_path, name, content, message):
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(AppError, match=message):
        extract_sections(path)


def test_potongan_tidak_melebihi_batas_dan_tidak_kehilangan_kata():
    text = " ".join(f"Kalimat nomor {number} berisi penjelasan." for number in range(200)) + " kata" * 600
    chunks = split_sections([Section("Halaman 1", text)])
    assert all(len(chunk.content) <= MAX_CHUNK_CHARS for chunk in chunks)
    assert set(text.split()) == set(" ".join(chunk.content for chunk in chunks).split())


def test_unggah_lalu_hapus_modul(db, module_uploaded):
    material = db.scalar(select(Material))
    assert material.status == "siap"
    assert db.scalars(select(MaterialChunk)).all()
    Browser("dimas").post(f"/guru/modul/{material.id}/hapus")
    db.expire_all()
    assert db.scalars(select(Material)).all() == []
    assert db.scalars(select(MaterialChunk)).all() == []


def test_modul_gagal_menampilkan_alasannya(school):
    page = Browser("dimas").post(
        "/guru/modul",
        {"scope_key": school.scope_key("IPA")},
        files={"file": ("scan.pdf", make_pdf([""]))},
    )
    assert "OCR" in Browser("dimas").get("/guru/modul").text
    assert page.status_code == 200


def test_guru_tidak_bisa_menyentuh_mapel_lain(db, module_uploaded):
    school = module_uploaded
    browser = Browser("andi")
    assert "Modul IPA" not in browser.get("/guru/modul").text
    material = db.scalar(select(Material))
    assert browser.post(f"/guru/modul/{material.id}/hapus").status_code == 404
    files = {"file": ("ipa.docx", make_docx(PHOTOSYNTHESIS))}
    page = browser.post("/guru/modul", {"scope_key": school.scope_key("IPA")}, files=files).text
    assert "tidak tersedia untuk Anda" in page
