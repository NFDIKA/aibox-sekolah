import pytest
from sqlalchemy import select

from app.main import app
from app.modules.ai.factory import get_ai_client
from app.modules.ai.fake import FakeAIClient
from app.modules.inbox.models import ForwardedQuestion
from app.modules.tutor.models import TutorExchange
from app.modules.tutor.prompts import NOT_FOUND_MARKER
from tests.conftest import Browser

UNKNOWN = "Siapa penemu mesin uap pertama?"


def ask(browser: Browser, school, question: str, **extra) -> dict:
    form = {"scope_key": school.scope_key("IPA"), "question": question, **extra}
    response = browser.post("/tutor/tanya", form, headers={"Accept": "application/json"})
    assert response.status_code == 200, response.text
    return response.json()


def test_jawaban_dari_modul_menyebut_sumber(module_uploaded):
    reply = ask(Browser("raka"), module_uploaded, "Di mana fotosintesis berlangsung?")
    assert "kloroplas" in reply["answer"]
    assert reply["sources"] == ["Modul IPA · Fotosintesis"]
    assert not reply["can_forward"]


def test_pertanyaan_di_luar_modul_tidak_ditebak(module_uploaded):
    reply = ask(Browser("raka"), module_uploaded, UNKNOWN)
    assert "belum ada di modul" in reply["answer"]
    assert reply["sources"] == [] and reply["can_forward"]


def test_ai_yang_menyatakan_tidak_ada_juga_dihormati(module_uploaded):
    class UnsureAI(FakeAIClient):
        def chat(self, messages, json_schema=None):
            return NOT_FOUND_MARKER

    app.dependency_overrides[get_ai_client] = UnsureAI
    try:
        reply = ask(Browser("raka"), module_uploaded, "Apa itu fotosintesis?")
    finally:
        app.dependency_overrides.clear()
    assert reply["can_forward"] and NOT_FOUND_MARKER not in reply["answer"]


def test_siswa_selalu_mode_bimbing(db, module_uploaded):
    ask(Browser("raka"), module_uploaded, "Apa hasil fotosintesis?", mode="langsung")
    ask(Browser("dimas"), module_uploaded, "Apa hasil fotosintesis?", mode="langsung")
    assert db.scalars(select(TutorExchange.mode).order_by(TutorExchange.id)).all() == ["bimbing", "langsung"]


@pytest.mark.parametrize(
    ("question", "uses_previous_topic"),
    [
        ("Contohnya apa?", True),
        ("Kenapa itu penting?", True),
        ("dari tanah", True),  # siswa menjawab pancingan tutor
        ("Siapa presiden pertama Indonesia?", False),
        ("sebutkan ibu kota Jepang", False),
    ],
)
def test_pertanyaan_lanjutan_memakai_konteks_sebelumnya(module_uploaded, question, uses_previous_topic):
    browser = Browser("raka")
    ask(browser, module_uploaded, "Apa bahan fotosintesis?")
    assert bool(ask(browser, module_uploaded, question)["sources"]) is uses_previous_topic


def test_isi_pertanyaan_tidak_dijalankan_sebagai_html(module_uploaded):
    browser = Browser("raka")
    ask(browser, module_uploaded, "<script>alert(1)</script>")
    assert "<script>alert(1)</script>" not in browser.get("/tutor").text


def test_alur_teruskan_jawab_dan_jadi_pengetahuan(db, module_uploaded):
    student, teacher = Browser("raka"), Browser("dimas")
    exchange_id = ask(student, module_uploaded, UNKNOWN)["id"]
    for _ in range(2):  # menekan tombol dua kali tidak membuat pertanyaan ganda
        assert student.post(f"/tutor/{exchange_id}/teruskan").status_code == 200
    question = db.scalars(select(ForwardedQuestion)).one()

    assert UNKNOWN in teacher.get("/guru/pertanyaan").text
    form = {"answer": "Mesin uap pertama dibuat Thomas Savery.", "add_to_knowledge": "true"}
    teacher.post(f"/guru/pertanyaan/{question.id}/jawab", form)
    assert "Thomas Savery" in student.get("/").text

    reply = ask(Browser("nadia"), module_uploaded, UNKNOWN)
    assert "Thomas Savery" in reply["answer"]
    assert "Raka" not in teacher.get("/guru/modul").text


def test_pertanyaan_hanya_terlihat_guru_dan_siswa_yang_tepat(db, module_uploaded):
    student = Browser("raka")
    exchange_id = ask(student, module_uploaded, UNKNOWN)["id"]
    assert Browser("nadia").post(f"/tutor/{exchange_id}/teruskan").status_code == 404
    student.post(f"/tutor/{exchange_id}/teruskan")
    question = db.scalars(select(ForwardedQuestion)).one()
    other_teacher = Browser("andi")
    assert UNKNOWN not in other_teacher.get("/guru/pertanyaan").text
    other_teacher.post(f"/guru/pertanyaan/{question.id}/jawab", {"answer": "x"})
    db.expire_all()
    assert db.get(ForwardedQuestion, question.id).answer is None


def test_koreksi_guru_mengganti_jawaban_dan_pengetahuan(db, module_uploaded):
    student, teacher = Browser("raka"), Browser("dimas")
    student.post(f"/tutor/{ask(student, module_uploaded, UNKNOWN)['id']}/teruskan")
    question = db.scalars(select(ForwardedQuestion)).one()
    url = f"/guru/pertanyaan/{question.id}"
    teacher.post(f"{url}/koreksi", {"answer": "terlalu cepat"})  # belum pernah dijawab
    teacher.post(f"{url}/jawab", {"answer": "Penemunya Albert Einstein.", "add_to_knowledge": "true"})
    teacher.post(f"{url}/koreksi", {"answer": "Penemunya Thomas Savery.", "add_to_knowledge": "true"})

    page = student.get("/").text
    assert "Thomas Savery" in page and "Einstein" not in page and "dikoreksi" in page
    answer = ask(Browser("nadia"), module_uploaded, UNKNOWN)["answer"]
    assert "Thomas Savery" in answer and "Einstein" not in answer

    # Batal dipakai siswa lain: pengetahuannya hilang, jawaban untuk penanya tetap ada.
    teacher.post(f"{url}/koreksi", {"answer": "Penemunya Thomas Savery."})
    assert ask(Browser("nadia"), module_uploaded, UNKNOWN)["can_forward"]
    assert "Thomas Savery" in student.get("/").text


def test_materi_jawaban_guru_tetap_bisa_dihapus(db, module_uploaded):
    student, teacher = Browser("raka"), Browser("dimas")
    student.post(f"/tutor/{ask(student, module_uploaded, UNKNOWN)['id']}/teruskan")
    question = db.scalars(select(ForwardedQuestion)).one()
    teacher.post(f"/guru/pertanyaan/{question.id}/jawab", {"answer": "Thomas Savery.", "add_to_knowledge": "true"})
    db.refresh(question)
    assert teacher.post(f"/guru/modul/{question.material_id}/hapus").status_code == 200
    db.refresh(question)
    assert question.material_id is None and question.answer == "Thomas Savery."


def test_guru_lain_tidak_bisa_mengoreksi(db, module_uploaded):
    student = Browser("raka")
    student.post(f"/tutor/{ask(student, module_uploaded, UNKNOWN)['id']}/teruskan")
    question = db.scalars(select(ForwardedQuestion)).one()
    Browser("dimas").post(f"/guru/pertanyaan/{question.id}/jawab", {"answer": "Thomas Savery."})
    Browser("andi").post(f"/guru/pertanyaan/{question.id}/koreksi", {"answer": "salah"})
    db.refresh(question)
    assert question.answer == "Thomas Savery."


def test_halaman_modul_ikut_dikirim_dan_beranda_melanjutkan(module_uploaded):
    browser = Browser("raka")
    assert "Mau buka buku yang mana" in browser.get("/").text
    reply = ask(browser, module_uploaded, "Di mana fotosintesis berlangsung?")
    assert 'data-title="Modul IPA"' in reply["html"] and "kloroplas" in reply["html"]
    page = browser.get("/").text
    assert "Di mana fotosintesis berlangsung?" in page and "Dari Modul IPA" in page


def test_potongan_html_dari_server_tetap_aman(module_uploaded):
    question = "<img src=x onerror=alert(1)> fotosintesis?"
    assert "<img" not in ask(Browser("raka"), module_uploaded, question)["html"]
