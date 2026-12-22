"""Pertanyaan siswa yang diteruskan ke guru dan jawabannya."""

from sqlalchemy import exists, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import utcnow
from app.core.errors import AppError, NotFoundError
from app.modules.academics.models import Teaching
from app.modules.academics.service import get_student_class
from app.modules.inbox.models import ForwardedQuestion
from app.modules.materials.models import Material
from app.modules.materials.service import add_teacher_answer, delete_material, update_teacher_answer
from app.modules.tutor.models import TutorExchange
from app.modules.users.models import User

ANSWERED_LIMIT = 20
_RELATIONS = (
    joinedload(ForwardedQuestion.student),
    joinedload(ForwardedQuestion.teacher),
    joinedload(ForwardedQuestion.school_class),
    joinedload(ForwardedQuestion.subject),
)


def forward(db: Session, student: User, exchange: TutorExchange) -> str:
    if exchange.is_answered:
        raise AppError("Pertanyaan ini sudah dijawab tutor.")
    if exchange.id in forwarded_exchange_ids(db, student.id):
        return "Pertanyaan ini sudah diteruskan ke gurumu."
    school_class = get_student_class(db, student.id)
    if school_class is None or school_class.grade != exchange.grade:
        raise AppError("Pertanyaan ini berasal dari kelas lamamu, jadi tidak bisa diteruskan.")
    db.add(
        ForwardedQuestion(
            exchange_id=exchange.id,
            student_id=student.id,
            class_id=school_class.id,
            subject_id=exchange.subject_id,
            question=exchange.question,
        )
    )
    db.commit()
    return "Diteruskan ke gurumu. Jawabannya akan muncul di Beranda."


def forwarded_exchange_ids(db: Session, student_id: int) -> set[int]:
    query = select(ForwardedQuestion.exchange_id).where(ForwardedQuestion.student_id == student_id)
    return set(db.scalars(query))


def list_for_student(db: Session, student: User) -> list[ForwardedQuestion]:
    query = (
        select(ForwardedQuestion)
        .options(*_RELATIONS)
        .where(ForwardedQuestion.student_id == student.id)
        .order_by(ForwardedQuestion.id.desc())
        .limit(ANSWERED_LIMIT)
    )
    return list(db.scalars(query))


def list_waiting(db: Session, teacher: User) -> list[ForwardedQuestion]:
    query = _for_teacher(teacher).where(ForwardedQuestion.answered_at.is_(None)).order_by(ForwardedQuestion.id)
    return list(db.scalars(query))


def list_answered(db: Session, teacher: User) -> list[ForwardedQuestion]:
    query = (
        _for_teacher(teacher)
        .where(ForwardedQuestion.answered_at.is_not(None))
        .order_by(ForwardedQuestion.answered_at.desc())
        .limit(ANSWERED_LIMIT)
    )
    return list(db.scalars(query))


def answer(db: Session, teacher: User, question_id: int, text: str, share: bool) -> Material | None:
    """Menyimpan jawaban. Mengembalikan materi yang perlu diindeks bila jawabannya dipakai tutor."""
    item = _get(db, teacher, question_id)
    if item.answered_at is not None:
        raise AppError("Pertanyaan ini sudah dijawab. Pakai Koreksi jawaban untuk mengubahnya.")
    item.answer, item.answered_by, item.answered_at = _clean(text), teacher.id, utcnow()
    return _sync_knowledge(db, teacher, item, share)


def correct(db: Session, teacher: User, question_id: int, text: str, share: bool) -> Material | None:
    """Mengganti jawaban yang sudah terkirim, termasuk salinannya di pengetahuan tutor."""
    item = _get(db, teacher, question_id)
    if item.answered_at is None:
        raise AppError("Pertanyaan ini belum dijawab.")
    text = _clean(text)
    if text != item.answer:
        item.answer, item.answered_by, item.corrected_at = text, teacher.id, utcnow()
    return _sync_knowledge(db, teacher, item, share)


def _sync_knowledge(db: Session, teacher: User, item: ForwardedQuestion, share: bool) -> Material | None:
    material = db.get(Material, item.material_id) if item.material_id else None
    if not share:
        item.material_id = None
        db.commit()
        if material is not None:
            delete_material(db, material)
        return None
    if material is None:
        grade = item.school_class.grade
        material = add_teacher_answer(db, teacher, item.subject_id, grade, item.question, item.answer)
        item.material_id = material.id
        db.commit()
    else:
        update_teacher_answer(db, material, item.question, item.answer)
    return material


def _get(db: Session, teacher: User, question_id: int) -> ForwardedQuestion:
    item = db.scalar(_for_teacher(teacher).where(ForwardedQuestion.id == question_id))
    if item is None:
        raise NotFoundError("Pertanyaan tidak ditemukan.")
    return item


def _clean(text: str) -> str:
    text = text.strip()
    if not text:
        raise AppError("Jawaban wajib diisi.")
    return text


def _for_teacher(teacher: User):
    """Guru hanya melihat pertanyaan dari kelas dan mapel yang ia ajar."""
    is_taught = exists().where(
        Teaching.teacher_id == teacher.id,
        Teaching.class_id == ForwardedQuestion.class_id,
        Teaching.subject_id == ForwardedQuestion.subject_id,
    )
    return select(ForwardedQuestion).options(*_RELATIONS).where(is_taught)
