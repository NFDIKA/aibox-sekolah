from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, utcnow


class TutorMode(StrEnum):
    GUIDED = "bimbing"
    DIRECT = "langsung"


class TutorExchange(Base):
    """Satu tanya jawab dengan tutor."""

    __tablename__ = "tutor_exchanges"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    grade: Mapped[int]
    mode: Mapped[str] = mapped_column(String(10))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    is_answered: Mapped[bool]  # False bila materinya tidak ada di modul
    sources: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Potongan modul yang dibaca AI: [{"title", "location", "text"}]
    excerpts: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
