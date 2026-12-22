from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.users.models import User


class SchoolClass(Base):
    __tablename__ = "school_classes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(20), unique=True)
    grade: Mapped[int]  # tingkat, misalnya 8


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)


class Enrollment(Base):
    """Keanggotaan kelas. Baris lama dipertahankan sebagai riwayat saat siswa pindah."""

    __tablename__ = "enrollments"
    __table_args__ = (Index("uq_active_enrollment", "student_id", unique=True, sqlite_where=text("is_active = 1")),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("school_classes.id"), index=True)
    is_active: Mapped[bool] = mapped_column(default=True)


class Teaching(Base):
    """Guru X mengajar mapel Y di kelas Z. Inilah dasar hak akses guru."""

    __tablename__ = "teachings"
    __table_args__ = (UniqueConstraint("teacher_id", "class_id", "subject_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("school_classes.id"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))

    teacher: Mapped[User] = relationship()
    school_class: Mapped[SchoolClass] = relationship()
    subject: Mapped[Subject] = relationship()
