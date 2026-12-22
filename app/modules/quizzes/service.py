"""Membuat, menyunting, dan menghapus paket soal milik guru."""

import logging
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError, NotFoundError
from app.modules.academics.service import LearningScope, teaches
from app.modules.ai.base import AIClient
from app.modules.materials.models import ProcessStatus
from app.modules.materials.retrieval import search
from app.modules.quizzes.generator import OPTION_LETTERS, QuizRequest, generate_questions
from app.modules.quizzes.models import Difficulty, QuestionKind, Quiz, QuizItem
from app.modules.users.models import User

logger = logging.getLogger(__name__)

MAX_QUESTIONS = 20
SOURCE_CHUNKS = 6
UNEXPECTED_ERROR = "Terjadi kesalahan saat membuat soal. Detailnya ada di log server."


@dataclass(frozen=True)
class ItemEdit:
    prompt: str
    options: list[str]
    answer: str
    explanation: str


def list_quizzes(db: Session, teacher: User) -> list[Quiz]:
    query = (
        select(Quiz)
        .options(joinedload(Quiz.school_class), joinedload(Quiz.subject))
        .where(Quiz.teacher_id == teacher.id)
        .order_by(Quiz.id.desc())
    )
    return list(db.scalars(query))


def get_quiz(db: Session, teacher: User, quiz_id: int) -> Quiz:
    quiz = db.get(Quiz, quiz_id)
    if quiz is None or quiz.teacher_id != teacher.id:
        raise NotFoundError("Paket soal tidak ditemukan.")
    return quiz


def create_quiz(
    db: Session,
    teacher: User,
    class_id: int,
    subject_id: int,
    topic: str,
    difficulty: Difficulty,
    choice_count: int,
    essay_count: int,
) -> Quiz:
    topic = " ".join(topic.split())
    if not topic or len(topic) > 150:
        raise AppError("Topik wajib diisi, maksimal 150 karakter.")
    if min(choice_count, essay_count) < 0 or not 1 <= choice_count + essay_count <= MAX_QUESTIONS:
        raise AppError(f"Jumlah soal harus 1 sampai {MAX_QUESTIONS}.")
    if not teaches(db, teacher.id, class_id, subject_id):
        raise AppError("Anda tidak mengajar mapel ini di kelas tersebut.")
    quiz = Quiz(
        teacher_id=teacher.id,
        class_id=class_id,
        subject_id=subject_id,
        topic=topic,
        difficulty=difficulty,
        choice_count=choice_count,
        essay_count=essay_count,
    )
    db.add(quiz)
    db.commit()
    return quiz


def generate_quiz(quiz_id: int, ai: AIClient) -> None:
    """Pekerjaan latar belakang: mencari materi lalu menyusun soalnya."""
    with SessionLocal() as db:
        quiz = db.get(Quiz, quiz_id)
        if quiz is None:
            return
        try:
            _fill_quiz(db, quiz, ai)
        except AppError as error:
            _mark_failed(db, quiz_id, error.message)
        except Exception:
            logger.exception("Gagal membuat paket soal %s", quiz_id)
            _mark_failed(db, quiz_id, UNEXPECTED_ERROR)


def update_items(db: Session, quiz: Quiz, edits: dict[int, ItemEdit]) -> None:
    for item in quiz.items:
        edit = edits.get(item.id)
        if edit is None:
            continue
        if not edit.prompt.strip() or not edit.answer.strip():
            raise AppError(f"Soal nomor {item.position}: pertanyaan dan jawaban wajib diisi.")
        if item.kind == QuestionKind.MULTIPLE_CHOICE:
            if len(edit.options) != len(OPTION_LETTERS) or not all(text.strip() for text in edit.options):
                raise AppError(f"Soal nomor {item.position}: keempat pilihan wajib diisi.")
            if edit.answer not in OPTION_LETTERS:
                raise AppError(f"Soal nomor {item.position}: kunci harus A, B, C, atau D.")
            item.options = [text.strip() for text in edit.options]
        item.prompt, item.answer = edit.prompt.strip(), edit.answer.strip()
        item.explanation = edit.explanation.strip()
    db.commit()


def delete_item(db: Session, quiz: Quiz, item_id: int) -> None:
    quiz.items = [item for item in quiz.items if item.id != item_id]
    _renumber(quiz.items)
    db.commit()


def delete_quiz(db: Session, quiz: Quiz) -> None:
    db.delete(quiz)
    db.commit()


def fail_interrupted_quizzes(db: Session) -> None:
    db.execute(
        update(Quiz)
        .where(Quiz.status == ProcessStatus.PROCESSING)
        .values(status=ProcessStatus.FAILED, note="Proses terputus. Buat ulang paket soal ini.")
    )
    db.commit()


def _fill_quiz(db: Session, quiz: Quiz, ai: AIClient) -> None:
    scope = LearningScope(quiz.subject.name, quiz.school_class.grade, quiz.subject_id)
    hits = search(db, ai, quiz.topic, scope.subject_id, scope.grade, SOURCE_CHUNKS)
    threshold = get_settings().similarity_threshold
    if not hits or hits[0].score < threshold:
        raise AppError("Topik ini tidak ditemukan di modul. Unggah modulnya dulu atau ubah topiknya.")
    request = QuizRequest(scope.label, quiz.topic, Difficulty(quiz.difficulty))
    plan = {QuestionKind.MULTIPLE_CHOICE: quiz.choice_count, QuestionKind.ESSAY: quiz.essay_count}
    items = [
        QuizItem(kind=kind, **question.model_dump())
        for kind, amount in plan.items()
        for question in generate_questions(ai, request, kind, amount, hits)
    ]
    if not items:
        raise AppError("AI belum berhasil menyusun soal yang layak. Coba lagi atau ubah topiknya.")
    _renumber(items)
    quiz.items, quiz.ai_model = items, ai.chat_id
    requested = quiz.choice_count + quiz.essay_count
    quiz.note = f"Hanya {len(items)} dari {requested} soal yang layak dipakai." if len(items) < requested else None
    quiz.status = ProcessStatus.READY
    db.commit()


def _renumber(items: list[QuizItem]) -> None:
    for position, item in enumerate(items, start=1):
        item.position = position


def _mark_failed(db: Session, quiz_id: int, message: str) -> None:
    db.rollback()
    db.execute(update(Quiz).where(Quiz.id == quiz_id).values(status=ProcessStatus.FAILED, note=message))
    db.commit()
