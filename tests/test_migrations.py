"""Database v0.1.0 harus terbaca tanpa kehilangan isi."""

import sqlite3

import pytest
from sqlalchemy import create_engine, inspect

import app.modules.registry  # noqa: F401
from app.core.database import Base
from app.core.migrations import LATEST_VERSION, prepare_database

ADDED_COLUMNS = {
    "tutor_exchanges": ["excerpts"],
    "quizzes": ["ai_model"],
    "forwarded_questions": ["corrected_at", "material_id"],
}


@pytest.fixture
def old_database(tmp_path):
    """Struktur v0.1.0 dibentuk dengan membuang kolom yang ditambahkan sesudahnya."""
    path = tmp_path / "aibox.db"
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    engine.dispose()
    with sqlite3.connect(path) as connection:
        # SQLite menolak membuang kolom yang punya foreign key, jadi tabel ini dibuat ulang.
        connection.execute("DROP TABLE forwarded_questions")
        connection.execute(
            "CREATE TABLE forwarded_questions (id INTEGER PRIMARY KEY, exchange_id INTEGER, student_id INTEGER, "
            "class_id INTEGER, subject_id INTEGER, question TEXT, answer TEXT, answered_by INTEGER, "
            "created_at DATETIME, answered_at DATETIME)"
        )
        connection.execute("ALTER TABLE tutor_exchanges DROP COLUMN excerpts")
        connection.execute("ALTER TABLE quizzes DROP COLUMN ai_model")
        connection.execute("INSERT INTO subjects VALUES (1, 'IPA')")
        connection.execute(
            "INSERT INTO materials (id, title, kind, subject_id, grade, uploaded_by, text_content, status, created_at) "
            "VALUES (7, 'T', 'jawaban_guru', 1, 8, 1, 'Pertanyaan: T?' || char(10) || 'Jawaban: J', "
            "'siap', '2026-12-22')"
        )
        connection.execute(
            "INSERT INTO forwarded_questions (id, subject_id, question, answer) "
            "VALUES (1, 1, 'T?', 'J'), (2, 1, 'X?', 'Y')"
        )
    connection.close()
    return path


def test_database_lama_diperbarui_dan_dicadangkan(old_database):
    engine = create_engine(f"sqlite:///{old_database}")
    for _ in range(2):  # menjalankan ulang tidak boleh mengubah apa pun
        prepare_database(engine, Base.metadata, old_database)
    for table, names in ADDED_COLUMNS.items():
        assert set(names) <= {column["name"] for column in inspect(engine).get_columns(table)}
    with engine.connect() as connection:
        rows = connection.exec_driver_sql("SELECT id, answer, material_id FROM forwarded_questions").all()
        assert rows == [(1, "J", 7), (2, "Y", None)]
        assert connection.exec_driver_sql("PRAGMA user_version").scalar_one() == LATEST_VERSION
    engine.dispose()
    assert (old_database.parent / "aibox-sebelum-pembaruan-v0.db").exists()


def test_database_baru_langsung_versi_terakhir(tmp_path):
    path = tmp_path / "baru.db"
    engine = create_engine(f"sqlite:///{path}")
    prepare_database(engine, Base.metadata, path)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA user_version").scalar_one() == LATEST_VERSION
    engine.dispose()
    assert [item.name for item in tmp_path.glob("*pembaruan*")] == []
