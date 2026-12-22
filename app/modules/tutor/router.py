from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import Response

from app.core.web import render, templates
from app.modules.academics import service as academics
from app.modules.ai.factory import AI
from app.modules.auth.dependencies import CurrentUser, DbSession, LearnerUser, StudentUser, verify_csrf
from app.modules.inbox import service as inbox
from app.modules.tutor import service
from app.modules.tutor.answers import split_closing_question
from app.modules.tutor.models import TutorExchange, TutorMode
from app.modules.users.models import Role

templates.env.filters["pisah_pancingan"] = split_closing_question
router = APIRouter(prefix="/tutor", dependencies=[Depends(verify_csrf)])


@router.get("")
def tutor_page(request: Request, db: DbSession, current: LearnerUser, mapel: str = "") -> Response:
    scopes = academics.list_scopes(db, current.user)
    scope = next((item for item in scopes if item.key == mapel), scopes[0] if scopes else None)
    return render(
        request,
        "tutor/index.html",
        current,
        scopes=scopes,
        scope=scope,
        exchanges=service.list_exchanges(db, current.user, scope) if scope else [],
        forwarded_ids=inbox.forwarded_exchange_ids(db, current.user.id),
        is_student=current.user.role == Role.STUDENT,
    )


@router.post("/tanya")
def ask(
    db: DbSession,
    current: LearnerUser,
    ai: AI,
    scope_key: Annotated[str, Form()],
    question: Annotated[str, Form()],
    mode: Annotated[TutorMode, Form()] = TutorMode.GUIDED,
) -> dict[str, Any]:
    scope = academics.get_scope(db, current.user, scope_key)
    exchange = service.ask(db, ai, current.user, scope, question, mode)
    return {
        "id": exchange.id,
        "answer": exchange.answer,
        "sources": exchange.sources,
        "can_forward": not exchange.is_answered and current.user.role == Role.STUDENT,
        "html": _render_exchange(exchange, current),
    }


@router.post("/{exchange_id}/teruskan")
def forward_to_teacher(db: DbSession, current: StudentUser, exchange_id: int) -> dict[str, str]:
    exchange = service.get_exchange(db, current.user, exchange_id)
    return {"message": inbox.forward(db, current.user, exchange)}


def _render_exchange(exchange: TutorExchange, current: CurrentUser) -> str:
    """Tampilan satu tanya jawab, sama persis dengan yang dipakai saat halaman dibuka."""
    template = templates.get_template("tutor/_exchange.html")
    return template.render(item=exchange, is_student=current.user.role == Role.STUDENT, forwarded_ids=set())
