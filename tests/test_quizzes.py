import json
from io import BytesIO

from docx import Document
from sqlalchemy import select

from app.modules.ai.fake import FakeAIClient
from app.modules.materials.retrieval import SearchHit
from app.modules.quizzes.generator import QuizRequest, generate_questions
from app.modules.quizzes.models import Difficulty, QuestionKind, Quiz
from tests.conftest import Browser


def create_quiz(browser: Browser, school, **overrides):
    form = {
        "teaching": school.teaching_key("8B", "IPA"),
        "topic": "Fotosintesis",
        "difficulty": "sedang",
        "choice_count": 2,
        "essay_count": 1,
    }
    return browser.post("/guru/soal", form | overrides)


def read_docx(content: bytes) -> str:
    return "\n".join(paragraph.text for paragraph in Document(BytesIO(content)).paragraphs)


def test_buat_soal_dan_unduh_word(db, module_uploaded):
    browser = Browser("dimas")
    create_quiz(browser, module_uploaded)
    quiz = db.scalars(select(Quiz)).one()
    assert quiz.status == "siap"
    assert [item.kind for item in quiz.items] == ["pilihan ganda", "pilihan ganda", "uraian"]
    student_file = read_docx(browser.get(f"/guru/soal/{quiz.id}/unduh").content)
    teacher_file = read_docx(browser.get(f"/guru/soal/{quiz.id}/unduh?kunci=true").content)
    assert "Jawaban:" not in student_file and "Pembahasan:" not in student_file
    assert "Jawaban: A" in teacher_file


def test_topik_di_luar_modul_dan_jumlah_salah_ditolak(db, module_uploaded):
    browser = Browser("dimas")
    create_quiz(browser, module_uploaded, topic="Perang Diponegoro")
    assert db.scalars(select(Quiz)).one().status == "gagal"
    assert "Jumlah soal harus" in create_quiz(browser, module_uploaded, choice_count=0, essay_count=0).text
    assert "Jumlah soal harus" in create_quiz(browser, module_uploaded, choice_count=30, essay_count=-10).text


def test_guru_lain_tidak_bisa_membuka_atau_membuat(db, module_uploaded):
    create_quiz(Browser("dimas"), module_uploaded)
    quiz = db.scalars(select(Quiz)).one()
    other = Browser("andi")
    assert other.get(f"/guru/soal/{quiz.id}").status_code == 404
    assert other.get(f"/guru/soal/{quiz.id}/unduh?kunci=true").status_code == 404
    assert "tidak mengajar" in create_quiz(other, module_uploaded).text


def test_sunting_dan_hapus_butir(db, module_uploaded):
    browser = Browser("dimas")
    create_quiz(browser, module_uploaded)
    quiz = db.scalars(select(Quiz)).one()
    first, second = quiz.items[0], quiz.items[1]
    form = {
        f"prompt_{first.id}": "Soal baru?",
        f"option_{first.id}": ["satu", "dua", "tiga", "empat"],
        f"answer_{first.id}": "C",
        f"explanation_{first.id}": "",
    }
    browser.post(f"/guru/soal/{quiz.id}", form)
    browser.post(f"/guru/soal/{quiz.id}/butir/{second.id}/hapus")
    db.expire_all()
    items = db.get(Quiz, quiz.id).items
    assert (items[0].prompt, items[0].options[2], items[0].answer) == ("Soal baru?", "tiga", "C")
    assert [item.position for item in items] == [1, 2]


def test_hasil_ai_yang_buruk_disaring():
    def question(**changes):
        base = {"prompt": "Apa?", "options": ["a", "b", "c", "d"], "answer": "b", "explanation": ""}
        return base | changes

    replies = [
        "bukan json",
        json.dumps(
            {
                "questions": [
                    question(),
                    question(prompt="apa?"),
                    question(prompt="Tiga pilihan", options=["a", "b", "c"]),
                    question(prompt="Pilihan kembar", options=["a", "a", "c", "d"]),
                    question(prompt="Kunci aneh", answer="E"),
                ]
            }
        ),
        "{}",
        "{}",
    ]

    class MessyAI(FakeAIClient):
        def chat(self, messages, json_schema=None):
            return replies.pop(0)

    request = QuizRequest("IPA kelas 8", "Uji", Difficulty.EASY)
    hits = [SearchHit("Modul", "Halaman 1", "isi", 1.0)]
    result = generate_questions(MessyAI(), request, QuestionKind.MULTIPLE_CHOICE, 5, hits)
    assert [(item.prompt, item.answer) for item in result] == [("Apa?", "B")]
