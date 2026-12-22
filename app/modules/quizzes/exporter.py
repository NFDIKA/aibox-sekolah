"""Menyusun paket soal menjadi file Word."""

from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from app.modules.quizzes.generator import OPTION_LETTERS
from app.modules.quizzes.models import QuestionKind, Quiz, QuizItem

SECTION_TITLES = {
    QuestionKind.MULTIPLE_CHOICE: "Pilihan ganda",
    QuestionKind.ESSAY: "Uraian",
}


def export_quiz(quiz: Quiz, school_name: str, with_answers: bool) -> bytes:
    """`with_answers=False` untuk siswa, `True` untuk pegangan guru."""
    document = _new_document()
    _add_header(document, quiz, school_name, with_answers)
    for kind, title in SECTION_TITLES.items():
        items = [item for item in quiz.items if item.kind == kind]
        if items:
            document.add_heading(title, level=2)
            for item in items:
                _add_item(document, item, with_answers)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _new_document():
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.5)
    section.top_margin = section.bottom_margin = Cm(2)
    style = document.styles["Normal"]
    style.font.name, style.font.size = "Times New Roman", Pt(12)
    style.paragraph_format.space_after = Pt(4)
    return document


def _add_header(document, quiz: Quiz, school_name: str, with_answers: bool) -> None:
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading = title.add_run(f"{school_name}\n{quiz.topic}")
    heading.bold, heading.font.size = True, Pt(14)
    document.add_paragraph(f"Mata pelajaran: {quiz.subject.name}\nKelas: {quiz.school_class.name}")
    if with_answers:
        document.add_paragraph().add_run("KUNCI DAN PEMBAHASAN (PEGANGAN GURU)").bold = True
    else:
        document.add_paragraph("Nama: ______________________________     Nilai: __________")


def _add_item(document, item: QuizItem, with_answers: bool) -> None:
    question = document.add_paragraph(f"{item.position}. {item.prompt}")
    question.paragraph_format.keep_with_next = True
    question.paragraph_format.space_before = Pt(8)
    for letter, option in zip(OPTION_LETTERS, item.options, strict=False):
        line = document.add_paragraph(f"{letter.lower()}. {option}")
        line.paragraph_format.left_indent = Cm(0.8)
        line.paragraph_format.keep_with_next = letter != OPTION_LETTERS[-1] or with_answers
    if with_answers:
        answer = document.add_paragraph()
        answer.paragraph_format.left_indent = Cm(0.8)
        answer.add_run(f"Jawaban: {item.answer}").bold = True
        if item.explanation:
            answer.add_run(f"\nPembahasan: {item.explanation}")
    elif item.kind == QuestionKind.ESSAY:
        for _ in range(3):
            document.add_paragraph("_" * 68)
