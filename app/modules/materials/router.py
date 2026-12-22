from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request, UploadFile
from fastapi.responses import Response

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.web import redirect, render
from app.modules.academics import service as academics
from app.modules.ai.factory import AI
from app.modules.auth.dependencies import DbSession, TeacherUser, verify_csrf
from app.modules.materials import service
from app.modules.materials.models import ProcessStatus

PAGE_URL = "/guru/modul"
router = APIRouter(prefix=PAGE_URL, dependencies=[Depends(verify_csrf)])


@router.get("")
def materials_page(request: Request, db: DbSession, current: TeacherUser, ai: AI) -> Response:
    materials = service.list_materials(db, current.user)
    return render(
        request,
        "materials/index.html",
        current,
        materials=materials,
        scopes=academics.list_scopes(db, current.user),
        embedding_id=ai.embedding_id,
        is_processing=any(item.status == ProcessStatus.PROCESSING for item in materials),
    )


@router.post("")
def upload_material(
    db: DbSession,
    current: TeacherUser,
    ai: AI,
    background: BackgroundTasks,
    scope_key: Annotated[str, Form()],
    file: UploadFile,
    title: Annotated[str, Form()] = "",
) -> Response:
    max_mb = get_settings().max_upload_mb
    content = file.file.read(max_mb * 1024 * 1024 + 1)
    try:
        if len(content) > max_mb * 1024 * 1024:
            raise AppError(f"Ukuran file maksimal {max_mb} MB.")
        scope = academics.get_scope(db, current.user, scope_key)
        material = service.save_upload(db, current.user, scope, title, file.filename or "", content)
    except AppError as error:
        return redirect(PAGE_URL, error.message)
    background.add_task(service.index_material, material.id, ai)
    return redirect(PAGE_URL, "Modul diunggah dan sedang diproses.")


@router.post("/{material_id}/indeks")
def reindex_material(
    db: DbSession, current: TeacherUser, ai: AI, background: BackgroundTasks, material_id: int
) -> Response:
    material = service.get_material(db, current.user, material_id)
    service.restart_indexing(db, material)
    background.add_task(service.index_material, material.id, ai)
    return redirect(PAGE_URL, "Indeks ulang dimulai.")


@router.post("/{material_id}/hapus")
def delete_material(db: DbSession, current: TeacherUser, material_id: int) -> Response:
    service.delete_material(db, service.get_material(db, current.user, material_id))
    return redirect(PAGE_URL, "Materi dihapus. Tutor tidak lagi memakainya.")
