"""Koneksi SQLite, kelas dasar model, dan sesi database."""

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.migrations import prepare_database


class Base(DeclarativeBase):
    """Kelas dasar untuk semua tabel."""


# NullPool: jawaban AI bisa berlangsung menit-an, jadi koneksi tidak boleh
# saling menunggu giliran dari pool yang terbatas.
engine = create_engine(
    get_settings().database_url,
    connect_args={"check_same_thread": False, "timeout": 30},
    poolclass=NullPool,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


@event.listens_for(engine, "connect")
def _configure_sqlite(connection, _record) -> None:
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


def utcnow() -> datetime:
    """Waktu UTC tanpa zona, sesuai cara SQLite menyimpannya."""
    return datetime.now(UTC).replace(tzinfo=None)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def create_tables() -> None:
    import app.modules.registry  # noqa: F401  (mendaftarkan semua model)

    prepare_database(engine, Base.metadata, get_settings().database_path)
