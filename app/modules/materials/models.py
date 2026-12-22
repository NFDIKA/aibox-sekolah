from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.modules.academics.models import Subject


class MaterialKind(StrEnum):
    MODULE = "modul"
    TEACHER_ANSWER = "jawaban_guru"


class ProcessStatus(StrEnum):
    PROCESSING = "diproses"
    READY = "siap"
    FAILED = "gagal"


class Material(Base):
    """Sumber pengetahuan tutor: modul yang diunggah atau jawaban guru."""

    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    kind: Mapped[str] = mapped_column(String(20), default=MaterialKind.MODULE)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"), index=True)
    grade: Mapped[int]
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    stored_name: Mapped[str | None] = mapped_column(String(80))  # file di data/uploads
    text_content: Mapped[str | None] = mapped_column(Text)  # isi untuk jawaban guru
    status: Mapped[str] = mapped_column(String(20), default=ProcessStatus.PROCESSING)
    error_message: Mapped[str | None] = mapped_column(String(300))
    embedding_id: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    subject: Mapped[Subject] = relationship()


class MaterialChunk(Base):
    """Potongan modul beserta vektor maknanya, satuan terkecil dalam pencarian."""

    __tablename__ = "material_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), index=True)
    location: Mapped[str] = mapped_column(String(150))  # "Halaman 3" atau judul bagian
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[bytes] = mapped_column(LargeBinary)
