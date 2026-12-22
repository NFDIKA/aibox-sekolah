from datetime import datetime

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.modules.academics.models import SchoolClass, Subject
from app.modules.materials.models import Material  # noqa: F401  (tabel tujuan material_id)
from app.modules.users.models import User


class ForwardedQuestion(Base):
    """Pertanyaan yang tidak ada di modul dan diteruskan siswa ke gurunya."""

    __tablename__ = "forwarded_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    exchange_id: Mapped[int] = mapped_column(ForeignKey("tutor_exchanges.id"), unique=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("school_classes.id"))
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    answered_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    answered_at: Mapped[datetime | None]
    corrected_at: Mapped[datetime | None]
    # Materi yang dibuat dari jawaban ini, bila guru mengizinkannya dipakai siswa lain.
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id", ondelete="SET NULL"))

    student: Mapped[User] = relationship(foreign_keys=[student_id])
    teacher: Mapped[User | None] = relationship(foreign_keys=[answered_by])
    school_class: Mapped[SchoolClass] = relationship()
    subject: Mapped[Subject] = relationship()
