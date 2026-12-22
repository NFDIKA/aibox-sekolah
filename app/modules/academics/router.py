from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import Response

from app.core.errors import AppError
from app.core.web import redirect, render
from app.modules.academics import service
from app.modules.auth.dependencies import AdminUser, DbSession, verify_csrf

PAGE_URL = "/admin/akademik"
router = APIRouter(prefix=PAGE_URL, dependencies=[Depends(verify_csrf)])


def _run(action: Callable[[], None], success_message: str) -> Response:
    try:
        action()
    except AppError as error:
        return redirect(PAGE_URL, error.message)
    return redirect(PAGE_URL, success_message)


@router.get("")
def academics_page(request: Request, db: DbSession, current: AdminUser) -> Response:
    return render(
        request,
        "academics/index.html",
        current,
        classes=service.list_classes(db),
        student_counts=service.count_students_per_class(db),
        subjects=service.list_subjects(db),
        teachers=service.list_teachers(db),
        teachings=service.list_teachings(db),
    )


@router.post("/kelas")
def add_class(
    db: DbSession, _current: AdminUser, name: Annotated[str, Form()], grade: Annotated[int, Form()]
) -> Response:
    return _run(lambda: service.add_class(db, name, grade), "Kelas ditambahkan.")


@router.post("/mapel")
def add_subject(db: DbSession, _current: AdminUser, name: Annotated[str, Form()]) -> Response:
    return _run(lambda: service.add_subject(db, name), "Mapel ditambahkan.")


@router.post("/pengajaran")
def add_teaching(
    db: DbSession,
    _current: AdminUser,
    teacher_id: Annotated[int, Form()],
    class_id: Annotated[int, Form()],
    subject_id: Annotated[int, Form()],
) -> Response:
    return _run(lambda: service.add_teaching(db, teacher_id, class_id, subject_id), "Pengajaran ditambahkan.")


@router.post("/pengajaran/{teaching_id}/hapus")
def delete_teaching(db: DbSession, _current: AdminUser, teaching_id: int) -> Response:
    return _run(lambda: service.delete_teaching(db, teaching_id), "Pengajaran dihapus.")
