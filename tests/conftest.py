"""Perlengkapan bersama: database sementara, data sekolah kecil, dan alat login."""

import os
import re
import tempfile
from dataclasses import dataclass, field
from io import BytesIO

os.environ["AIBOX_DATA_DIR"] = tempfile.mkdtemp(prefix="aibox-test-")
os.environ["AIBOX_AI_PROVIDER"] = "fake"
os.environ["AIBOX_MIN_SIMILARITY"] = "0.15"

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, create_tables, engine
from app.core.security import hash_password
from app.main import app
from app.modules.academics import service as academics
from app.modules.users.models import Role
from app.modules.users.service import create_user

PASSWORD = "rahasia123"
PASSWORD_HASH = hash_password(PASSWORD)
PHOTOSYNTHESIS = [
    "Fotosintesis berlangsung di dalam kloroplas yang mengandung klorofil hijau.",
    "Bahan fotosintesis adalah air dan karbon dioksida dari udara sekitar tumbuhan.",
    "Hasil fotosintesis berupa glukosa dan oksigen yang dilepas melalui stomata.",
    "Laju fotosintesis dipengaruhi intensitas cahaya, suhu lingkungan, dan ketersediaan air.",
]


@dataclass
class School:
    class_ids: dict[str, int] = field(default_factory=dict)
    subject_ids: dict[str, int] = field(default_factory=dict)
    user_ids: dict[str, int] = field(default_factory=dict)

    def scope_key(self, subject: str) -> str:
        return f"{self.subject_ids[subject]}-8"

    def teaching_key(self, class_name: str, subject: str) -> str:
        return f"{self.class_ids[class_name]}-{self.subject_ids[subject]}"


class Browser:
    """TestClient yang mengisi token CSRF sendiri seperti browser sungguhan."""

    def __init__(self, username: str | None = None) -> None:
        self.http = TestClient(app)
        if username:
            response = self.http.post("/login", data={"username": username, "password": PASSWORD})
            assert response.status_code == 200, response.text

    def get(self, url: str, **kwargs):
        return self.http.get(url, **kwargs)

    def post(self, url: str, data: dict | None = None, **kwargs):
        page = self.http.get("/akun/password").text
        token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        return self.http.post(url, data={"csrf_token": token, **(data or {})}, **kwargs)


@pytest.fixture(autouse=True)
def clean_database():
    create_tables()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def school(db: Session) -> School:
    """8A dan 8B. Dimas mengajar IPA di 8B, Andi mengajar Matematika di 8B."""
    data = School()
    for name in ("8A", "8B"):
        academics.add_class(db, name, 8)
    for name in ("IPA", "Matematika"):
        academics.add_subject(db, name)
    data.class_ids = {item.name: item.id for item in academics.list_classes(db)}
    data.subject_ids = {item.name: item.id for item in academics.list_subjects(db)}
    people = [("admin", Role.ADMIN, None), ("dimas", Role.TEACHER, None), ("andi", Role.TEACHER, None)]
    people += [("raka", Role.STUDENT, "8B"), ("nadia", Role.STUDENT, "8B")]
    for username, role, class_name in people:
        user, _ = create_user(db, username.title(), username, role, data.class_ids.get(class_name))
        user.password_hash, user.must_change_password = PASSWORD_HASH, False
        data.user_ids[username] = user.id
    db.commit()
    academics.add_teaching(db, data.user_ids["dimas"], data.class_ids["8B"], data.subject_ids["IPA"])
    academics.add_teaching(db, data.user_ids["andi"], data.class_ids["8B"], data.subject_ids["Matematika"])
    return data


def make_docx(paragraphs: list[str], heading: str = "Fotosintesis") -> bytes:
    document = Document()
    document.add_heading(heading, level=1)
    for text in paragraphs:
        document.add_paragraph(text)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def module_uploaded(school: School) -> School:
    response = Browser("dimas").post(
        "/guru/modul",
        {"scope_key": school.scope_key("IPA"), "title": "Modul IPA"},
        files={"file": ("ipa.docx", make_docx(PHOTOSYNTHESIS))},
    )
    assert "Modul IPA" in response.text
    return school
