"""Menyesuaikan database versi lama tanpa menghapus isinya.

Nomor versi disimpan di `PRAGMA user_version`. Untuk mengubah struktur tabel: ubah
modelnya, lalu tambahkan satu langkah di AKHIR `MIGRATIONS`. Langkah lama jangan diubah.
"""

import logging
import sqlite3
from pathlib import Path

from sqlalchemy import Connection, Engine, MetaData, inspect

logger = logging.getLogger(__name__)

MIGRATIONS: tuple[tuple[str, ...], ...] = (
    # 1: v0.2.0, kutipan modul di tutor, model pembuat soal, dan koreksi jawaban guru
    (
        "ALTER TABLE tutor_exchanges ADD COLUMN excerpts JSON NOT NULL DEFAULT '[]'",
        "ALTER TABLE quizzes ADD COLUMN ai_model VARCHAR(80)",
        "ALTER TABLE forwarded_questions ADD COLUMN corrected_at DATETIME",
        "ALTER TABLE forwarded_questions ADD COLUMN material_id INTEGER REFERENCES materials(id) ON DELETE SET NULL",
        # Menyambungkan jawaban lama dengan materi yang dibuat darinya.
        """UPDATE forwarded_questions AS f SET material_id = (
            SELECT m.id FROM materials AS m
            WHERE m.kind = 'jawaban_guru' AND m.subject_id = f.subject_id
              AND m.text_content = 'Pertanyaan: ' || f.question || char(10) || 'Jawaban: ' || f.answer
            LIMIT 1
        ) WHERE answer IS NOT NULL""",
    ),
)
LATEST_VERSION = len(MIGRATIONS)


def prepare_database(engine: Engine, metadata: MetaData, path: Path) -> None:
    """Membuat tabel untuk database baru, atau memperbarui database lama."""
    is_new = not inspect(engine).get_table_names()
    if not is_new:
        _upgrade(engine, path)
    metadata.create_all(engine)
    if is_new:
        with engine.begin() as connection:
            _set_version(connection, LATEST_VERSION)


def _upgrade(engine: Engine, path: Path) -> None:
    with engine.connect() as connection:
        version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
    if version >= LATEST_VERSION:
        return
    backup = _back_up(path, version)
    logger.info("Memperbarui database dari versi %s ke %s. Salinan lama: %s", version, LATEST_VERSION, backup.name)
    for number, statements in enumerate(MIGRATIONS[version:], start=version + 1):
        with engine.begin() as connection:
            # Tanpa BEGIN, sqlite3 menyimpan setiap ALTER sendiri-sendiri dan bisa berhenti di tengah.
            connection.exec_driver_sql("BEGIN")
            for statement in statements:
                connection.exec_driver_sql(statement)
            _set_version(connection, number)


def _back_up(path: Path, version: int) -> Path:
    backup = path.with_name(f"{path.stem}-sebelum-pembaruan-v{version}{path.suffix}")
    source, target = sqlite3.connect(path), sqlite3.connect(backup)
    try:
        source.backup(target)
    finally:
        source.close()
        target.close()
    return backup


def _set_version(connection: Connection, version: int) -> None:
    connection.exec_driver_sql(f"PRAGMA user_version = {int(version)}")
