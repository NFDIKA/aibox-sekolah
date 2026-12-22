from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow
from app.modules.academics.models import SchoolClass, Subject
from app.modules.materials.models import ProcessStatus


class Difficulty(StrEnum):
    EASY = "mudah"
    MEDIUM = "sedang"
    HOTS = "hots"


class QuestionKind(StrEnum):
    MULTIPLE_CHOICE = "pilihan ganda"
    ESSAY = "uraian"


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("school_classes.id"))
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    topic: Mapped[str] = mapped_column(String(150))
    difficulty: Mapped[str] = mapped_column(String(10))
    choice_count: Mapped[int]
    essay_count: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default=ProcessStatus.PROCESSING)
    note: Mapped[str | None] = mapped_column(String(300))  # alasan gagal atau catatan hasil
    ai_model: Mapped[str | None] = mapped_column(String(80))  # kosong untuk paket sebelum v0.2.0
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    school_class: Mapped[SchoolClass] = relationship()
    subject: Mapped[Subject] = relationship()
    items: Mapped[list["QuizItem"]] = relationship(order_by="QuizItem.position", cascade="all, delete-orphan")


class QuizItem(Base):
    __tablename__ = "quiz_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"), index=True)
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(20))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON, default=list)
    answer: Mapped[str] = mapped_column(Text)  # huruf A-D, atau jawaban uraian
    explanation: Mapped[str] = mapped_column(Text, default="")
