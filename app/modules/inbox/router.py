from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import Response

from app.core.errors import AppError
from app.core.web import redirect, render
from app.modules.ai.base import AIClient
from app.modules.ai.factory import AI
from app.modules.auth.dependencies import DbSession, TeacherUser, verify_csrf
from app.modules.inbox import service
from app.modules.materials.models import Material
from app.modules.materials.service import index_material

PAGE_URL = "/guru/pertanyaan"
router = APIRouter(prefix=PAGE_URL, dependencies=[Depends(verify_csrf)])


@router.get("")
def inbox_page(request: Request, db: DbSession, current: TeacherUser) -> Response:
    return render(
        request,
        "inbox/index.html",
        current,
        waiting=service.list_waiting(db, current.user),
        answered=service.list_answered(db, current.user),
    )


@dataclass
class AnswerForm:
    answer: Annotated[str, Form()] = ""
    add_to_knowledge: Annotated[bool, Form()] = False


@router.post("/{question_id}/jawab")
def answer_question(
    db: DbSession,
    current: TeacherUser,
    ai: AI,
    background: BackgroundTasks,
    question_id: int,
    form: Annotated[AnswerForm, Depends()],
) -> Response:
    try:
        material = service.answer(db, current.user, question_id, form.answer, form.add_to_knowledge)
    except AppError as error:
        return redirect(PAGE_URL, error.message)
    return _finish("Jawaban terkirim ke siswa.", material, ai, background)


@router.post("/{question_id}/koreksi")
def correct_answer(
    db: DbSession,
    current: TeacherUser,
    ai: AI,
    background: BackgroundTasks,
    question_id: int,
    form: Annotated[AnswerForm, Depends()],
) -> Response:
    try:
        material = service.correct(db, current.user, question_id, form.answer, form.add_to_knowledge)
    except AppError as error:
        return redirect(PAGE_URL, error.message)
    return _finish("Koreksi disimpan. Siswa melihat jawaban terbaru.", material, ai, background)


def _finish(message: str, material: Material | None, ai: AIClient, background: BackgroundTasks) -> Response:
    if material is None:
        return redirect(PAGE_URL, message)
    background.add_task(index_material, material.id, ai)
    return redirect(PAGE_URL, f"{message} Tutor juga memakainya untuk siswa lain.")
