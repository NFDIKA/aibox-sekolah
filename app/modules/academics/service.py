"""Kelas, mapel, pengajaran, dan cakupan belajar setiap pengguna."""

from dataclasses import dataclass

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError, NotFoundError
from app.modules.academics.models import Enrollment, SchoolClass, Subject, Teaching
from app.modules.users.models import Role, User


@dataclass(frozen=True, order=True)
class LearningScope:
    """Mapel pada tingkat tertentu, misalnya IPA kelas 8. Modul berlaku per cakupan ini."""

    subject_name: str
    grade: int
    subject_id: int

    @property
    def key(self) -> str:
        return f"{self.subject_id}-{self.grade}"

    @property
    def label(self) -> str:
        return f"{self.subject_name} kelas {self.grade}"


# --- Kelas dan mapel ---


def list_classes(db: Session) -> list[SchoolClass]:
    return list(db.scalars(select(SchoolClass).order_by(SchoolClass.grade, SchoolClass.name)))


def count_students_per_class(db: Session) -> dict[int, int]:
    query = select(Enrollment.class_id, func.count()).where(Enrollment.is_active).group_by(Enrollment.class_id)
    return dict(db.execute(query).all())


def list_subjects(db: Session) -> list[Subject]:
    return list(db.scalars(select(Subject).order_by(Subject.name)))


def add_class(db: Session, name: str, grade: int) -> None:
    name = name.strip()
    if not name or len(name) > 20:
        raise AppError("Nama kelas wajib diisi, maksimal 20 karakter.")
    if not 1 <= grade <= 12:
        raise AppError("Tingkat harus antara 1 dan 12.")
    _add_unique(db, SchoolClass(name=name, grade=grade), f"Kelas {name} sudah ada.")


def add_subject(db: Session, name: str) -> None:
    name = " ".join(name.split())
    if not name or len(name) > 60:
        raise AppError("Nama mapel wajib diisi, maksimal 60 karakter.")
    _add_unique(db, Subject(name=name), f"Mapel {name} sudah ada.")


# --- Pengajaran ---


def list_teachings(db: Session, teacher_id: int | None = None) -> list[Teaching]:
    query = select(Teaching).options(
        joinedload(Teaching.teacher), joinedload(Teaching.school_class), joinedload(Teaching.subject)
    )
    if teacher_id is not None:
        query = query.where(Teaching.teacher_id == teacher_id)
    return sorted(db.scalars(query), key=lambda item: (item.subject.name, item.school_class.name))


def teacher_names_by_subject(db: Session, school_class: SchoolClass | None) -> dict[int, str]:
    """Nama guru setiap mapel di satu kelas."""
    names: dict[int, list[str]] = {}
    for item in list_teachings(db) if school_class else []:
        if item.class_id == school_class.id:
            names.setdefault(item.subject_id, []).append(item.teacher.full_name)
    return {subject_id: ", ".join(teachers) for subject_id, teachers in names.items()}


def list_teachers(db: Session) -> list[User]:
    query = select(User).where(User.role == Role.TEACHER, User.is_active).order_by(User.full_name)
    return list(db.scalars(query))


def add_teaching(db: Session, teacher_id: int, class_id: int, subject_id: int) -> None:
    teacher = db.get(User, teacher_id)
    if teacher is None or teacher.role != Role.TEACHER:
        raise AppError("Guru tidak ditemukan.")
    if db.get(SchoolClass, class_id) is None or db.get(Subject, subject_id) is None:
        raise AppError("Kelas atau mapel tidak ditemukan.")
    teaching = Teaching(teacher_id=teacher_id, class_id=class_id, subject_id=subject_id)
    _add_unique(db, teaching, "Pengajaran ini sudah ada.")


def delete_teaching(db: Session, teaching_id: int) -> None:
    teaching = db.get(Teaching, teaching_id)
    if teaching is None:
        raise NotFoundError("Pengajaran tidak ditemukan.")
    db.delete(teaching)
    db.commit()


def teaches(db: Session, teacher_id: int, class_id: int, subject_id: int) -> bool:
    query = select(Teaching.id).where(
        Teaching.teacher_id == teacher_id, Teaching.class_id == class_id, Teaching.subject_id == subject_id
    )
    return db.scalar(query) is not None


# --- Siswa dan cakupan belajar ---


def get_student_class(db: Session, student_id: int) -> SchoolClass | None:
    query = (
        select(SchoolClass)
        .join(Enrollment, Enrollment.class_id == SchoolClass.id)
        .where(Enrollment.student_id == student_id, Enrollment.is_active)
    )
    return db.scalar(query)


def place_student(db: Session, student_id: int, class_id: int) -> None:
    """Menempatkan siswa di kelas dan menyimpan kelas lama sebagai riwayat. Pemanggil yang commit."""
    if db.get(SchoolClass, class_id) is None:
        raise AppError("Kelas tidak ditemukan.")
    current = get_student_class(db, student_id)
    if current is not None and current.id == class_id:
        return
    db.execute(update(Enrollment).where(Enrollment.student_id == student_id).values(is_active=False))
    db.add(Enrollment(student_id=student_id, class_id=class_id))
    db.flush()


def remove_enrollments(db: Session, student_id: int) -> None:
    db.execute(delete(Enrollment).where(Enrollment.student_id == student_id))


def list_scopes(db: Session, user: User) -> list[LearningScope]:
    """Siswa: mapel di kelasnya. Guru: mapel yang ia ajar."""
    query = (
        select(Subject.name, SchoolClass.grade, Subject.id)
        .select_from(Teaching)
        .join(Subject, Subject.id == Teaching.subject_id)
        .join(SchoolClass, SchoolClass.id == Teaching.class_id)
        .distinct()
    )
    if user.role == Role.STUDENT:
        school_class = get_student_class(db, user.id)
        if school_class is None:
            return []
        query = query.where(Teaching.class_id == school_class.id)
    else:
        query = query.where(Teaching.teacher_id == user.id)
    return sorted(LearningScope(*row) for row in db.execute(query))


def get_scope(db: Session, user: User, key: str) -> LearningScope:
    for scope in list_scopes(db, user):
        if scope.key == key:
            return scope
    raise NotFoundError("Mapel ini tidak tersedia untuk Anda.")


def _add_unique(db: Session, item: object, duplicate_message: str) -> None:
    db.add(item)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise AppError(duplicate_message) from error
