"""Alur tutor: cari di modul, jawab jika ada, dan jujur jika tidak ada."""

import re
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.errors import AppError, NotFoundError
from app.modules.academics.service import LearningScope
from app.modules.ai.base import AIClient
from app.modules.materials.retrieval import SearchHit, search
from app.modules.tutor.answers import interpret
from app.modules.tutor.models import TutorExchange, TutorMode
from app.modules.tutor.prompts import build_messages
from app.modules.users.models import Role, User

MAX_QUESTION_CHARS = 1000
HISTORY_LENGTH = 2  # tanya jawab sebelumnya yang ikut dikirim ke AI
HISTORY_WINDOW = timedelta(minutes=30)
FOLLOW_UP_MAX_WORDS = 8
REFERENCE_WORDS = re.compile(r"\b(\w{3,}nya|itu|ini|tadi|tersebut)\b", re.IGNORECASE)
QUESTION_START = re.compile(
    r"^(apa|siapa|kapan|mengapa|kenapa|bagaimana|berapa|di ?mana|jelaskan|sebutkan)\b", re.IGNORECASE
)
VISIBLE_EXCHANGES = 20
NOT_FOUND_ANSWER = "Materi ini belum ada di modul sekolah, jadi aku tidak mau menebak."


def ask(db: Session, ai: AIClient, user: User, scope: LearningScope, question: str, mode: TutorMode) -> TutorExchange:
    question = question.strip()
    if not question:
        raise AppError("Tulis pertanyaannya dulu.")
    if len(question) > MAX_QUESTION_CHARS:
        raise AppError(f"Pertanyaan maksimal {MAX_QUESTION_CHARS} karakter.")
    if user.role == Role.STUDENT:
        mode = TutorMode.GUIDED  # mode langsung hanya untuk guru

    history = _recent_history(db, user, scope)
    hits = _find_relevant(db, ai, scope, _expand_follow_up(question, history))
    answer = _generate_answer(ai, scope, question, mode, hits, history) if hits else None
    exchange = TutorExchange(
        user_id=user.id,
        subject_id=scope.subject_id,
        grade=scope.grade,
        mode=mode,
        question=question,
        answer=answer or NOT_FOUND_ANSWER,
        is_answered=answer is not None,
        sources=_source_labels(hits) if answer else [],
        excerpts=_excerpts(hits) if answer else [],
    )
    db.add(exchange)
    db.commit()
    return exchange


def list_exchanges(db: Session, user: User, scope: LearningScope) -> list[TutorExchange]:
    """Riwayat terakhir, dari yang paling lama ke yang terbaru."""
    query = (
        select(TutorExchange)
        .where(
            TutorExchange.user_id == user.id,
            TutorExchange.subject_id == scope.subject_id,
            TutorExchange.grade == scope.grade,
        )
        .order_by(TutorExchange.id.desc())
        .limit(VISIBLE_EXCHANGES)
    )
    return list(db.scalars(query))[::-1]


def last_answered(db: Session, user: User, scopes: list[LearningScope]) -> TutorExchange | None:
    """Tanya jawab terakhir yang masih termasuk mapel aktif siswa."""
    keys = {(scope.subject_id, scope.grade) for scope in scopes}
    query = (
        select(TutorExchange)
        .where(TutorExchange.user_id == user.id, TutorExchange.is_answered)
        .order_by(TutorExchange.id.desc())
        .limit(VISIBLE_EXCHANGES)
    )
    return next((item for item in db.scalars(query) if (item.subject_id, item.grade) in keys), None)


def get_exchange(db: Session, user: User, exchange_id: int) -> TutorExchange:
    exchange = db.get(TutorExchange, exchange_id)
    if exchange is None or exchange.user_id != user.id:
        raise NotFoundError("Pertanyaan tidak ditemukan.")
    return exchange


def _recent_history(db: Session, user: User, scope: LearningScope) -> list[TutorExchange]:
    oldest = utcnow() - HISTORY_WINDOW
    recent = [item for item in list_exchanges(db, user, scope) if item.is_answered and item.created_at > oldest]
    return recent[-HISTORY_LENGTH:]


def _expand_follow_up(question: str, history: list[TutorExchange]) -> str:
    """Menambahkan pertanyaan sebelumnya bila kalimat ini tidak bisa dipahami sendiri."""
    if history and _is_follow_up(question):
        return f"{history[-1].question} {question}"
    return question


def _is_follow_up(question: str) -> bool:
    """Benar untuk "Contohnya apa?" atau jawaban singkat siswa atas pancingan tutor."""
    if len(question.split()) > FOLLOW_UP_MAX_WORDS:
        return False
    is_question = question.endswith("?") or QUESTION_START.match(question) is not None
    return REFERENCE_WORDS.search(question) is not None or not is_question


def _find_relevant(db: Session, ai: AIClient, scope: LearningScope, query: str) -> list[SearchHit]:
    settings = get_settings()
    hits = search(db, ai, query, scope.subject_id, scope.grade, settings.top_k)
    return [hit for hit in hits if hit.score >= settings.similarity_threshold]


def _generate_answer(
    ai: AIClient,
    scope: LearningScope,
    question: str,
    mode: TutorMode,
    hits: list[SearchHit],
    history: list[TutorExchange],
) -> str | None:
    settings = get_settings()
    messages = build_messages(
        assistant=settings.assistant_name,
        school=settings.school_name,
        scope=scope.label,
        mode=mode,
        question=question,
        hits=hits,
        history=history,
    )
    return interpret(ai.chat(messages), settings.assistant_name)


def _excerpts(hits: list[SearchHit]) -> list[dict[str, str]]:
    """Satu kutipan per bagian modul. Potongan dari bagian yang sama digabung."""
    grouped: dict[tuple[str, str], list[str]] = {}
    for hit in hits:
        grouped.setdefault((hit.title, hit.location), []).append(hit.content)
    return [
        {"title": title, "location": location, "text": "\n\n".join(texts)}
        for (title, location), texts in grouped.items()
    ]


def _source_labels(hits: list[SearchHit]) -> list[str]:
    return list(dict.fromkeys(f"{hit.title} · {hit.location}" for hit in hits))
