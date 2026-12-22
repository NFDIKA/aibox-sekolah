from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import Response

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.web import DOCX_MEDIA_TYPE, download, redirect, render
from app.modules.academics import service as academics
from app.modules.ai.factory import AI
from app.modules.auth.dependencies import DbSession, TeacherUser, verify_csrf
from app.modules.materials.models import ProcessStatus
from app.modules.quizzes import service
from app.modules.quizzes.exporter import export_quiz
from app.modules.quizzes.generator import OPTION_LETTERS
from app.modules.quizzes.models import Difficulty, Quiz
from app.modules.quizzes.service import ItemEdit

PAGE_URL = "/guru/soal"
router = APIRouter(prefix=PAGE_URL, dependencies=[Depends(verify_csrf)])


@router.get("")
def quizzes_page(request: Request, db: DbSession, current: TeacherUser) -> Response:
    quizzes = service.list_quizzes(db, current.user)
    return render(
        request,
        "quizzes/index.html",
        current,
        quizzes=quizzes,
        teachings=academics.list_teachings(db, current.user.id),
        difficulties=list(Difficulty),
        max_questions=service.MAX_QUESTIONS,
        is_processing=any(quiz.status == ProcessStatus.PROCESSING for quiz in quizzes),
    )


@router.post("")
def create_quiz(
    db: DbSession,
    current: TeacherUser,
    ai: AI,
    background: BackgroundTasks,
    teaching: Annotated[str, Form(pattern=r"^\d+-\d+$")],  # "id kelas-id mapel"
    topic: Annotated[str, Form()],
    difficulty: Annotated[Difficulty, Form()],
    choice_count: Annotated[int, Form()] = 0,
    essay_count: Annotated[int, Form()] = 0,
) -> Response:
    class_id, subject_id = (int(part) for part in teaching.split("-"))
    try:
        quiz = service.create_quiz(db, current.user, class_id, subject_id, topic, difficulty, choice_count, essay_count)
    except AppError as error:
        return redirect(PAGE_URL, error.message)
    background.add_task(service.generate_quiz, quiz.id, ai)
    return redirect(f"{PAGE_URL}/{quiz.id}")


@router.get("/{quiz_id}")
def quiz_page(request: Request, db: DbSession, current: TeacherUser, quiz_id: int) -> Response:
    quiz = service.get_quiz(db, current.user, quiz_id)
    return render(
        request,
        "quizzes/detail.html",
        current,
        quiz=quiz,
        letters=OPTION_LETTERS,
        is_processing=quiz.status == ProcessStatus.PROCESSING,
    )


@router.post("/{quiz_id}")
async def save_quiz(request: Request, db: DbSession, current: TeacherUser, quiz_id: int) -> Response:
    quiz = service.get_quiz(db, current.user, quiz_id)
    try:
        service.update_items(db, quiz, _read_edits(quiz, await request.form()))
    except AppError as error:
        db.rollback()
        return redirect(f"{PAGE_URL}/{quiz_id}", error.message)
    return redirect(f"{PAGE_URL}/{quiz_id}", "Perubahan soal disimpan.")


@router.post("/{quiz_id}/butir/{item_id}/hapus")
def delete_item(db: DbSession, current: TeacherUser, quiz_id: int, item_id: int) -> Response:
    service.delete_item(db, service.get_quiz(db, current.user, quiz_id), item_id)
    return redirect(f"{PAGE_URL}/{quiz_id}", "Soal dihapus.")


@router.post("/{quiz_id}/hapus")
def delete_quiz(db: DbSession, current: TeacherUser, quiz_id: int) -> Response:
    service.delete_quiz(db, service.get_quiz(db, current.user, quiz_id))
    return redirect(PAGE_URL, "Paket soal dihapus.")


@router.get("/{quiz_id}/unduh")
def download_quiz(db: DbSession, current: TeacherUser, quiz_id: int, kunci: bool = False) -> Response:
    quiz = service.get_quiz(db, current.user, quiz_id)
    content = export_quiz(quiz, get_settings().school_name, with_answers=kunci)
    prefix = "kunci" if kunci else "soal"
    topic = "".join(char if char.isalnum() else "-" for char in quiz.topic.lower())
    return download(content, f"{prefix}-{topic}-{quiz.school_class.name}.docx", DOCX_MEDIA_TYPE)


def _read_edits(quiz: Quiz, form) -> dict[int, ItemEdit]:
    return {
        item.id: ItemEdit(
            prompt=str(form.get(f"prompt_{item.id}", "")),
            options=[str(value) for value in form.getlist(f"option_{item.id}")],
            answer=str(form.get(f"answer_{item.id}", "")),
            explanation=str(form.get(f"explanation_{item.id}", "")),
        )
        for item in quiz.items
        if f"prompt_{item.id}" in form
    }
