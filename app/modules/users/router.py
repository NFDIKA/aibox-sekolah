from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, UploadFile
from fastapi.responses import Response

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.web import XLSX_MEDIA_TYPE, download, redirect, render
from app.modules.academics import service as academics
from app.modules.auth.dependencies import AdminUser, DbSession, verify_csrf
from app.modules.users import importer, service
from app.modules.users.models import Role

router = APIRouter(prefix="/admin/pengguna", dependencies=[Depends(verify_csrf)])


def _parse_class_id(value: str) -> int | None:
    return int(value) if value.isdigit() else None


@router.get("")
def list_users(
    request: Request, db: DbSession, current: AdminUser, cari: str = "", peran: str = "", hal: int = 1
) -> Response:
    return render(
        request,
        "users/list.html",
        current,
        result=service.list_users(db, cari, peran, hal),
        counts=service.count_by_role(db),
        search=cari,
        selected_role=peran,
        roles=list(Role),
    )


@router.get("/baru")
def new_user_page(request: Request, db: DbSession, current: AdminUser) -> Response:
    return render(request, "users/form.html", current, classes=academics.list_classes(db), roles=list(Role))


@router.post("/baru")
def create_user(
    request: Request,
    db: DbSession,
    current: AdminUser,
    full_name: Annotated[str, Form()],
    username: Annotated[str, Form()],
    role: Annotated[str, Form()],
    class_id: Annotated[str, Form()] = "",
) -> Response:
    try:
        user, password = service.create_user(db, full_name, username, role, _parse_class_id(class_id))
    except AppError as error:
        values = {"full_name": full_name, "username": username, "role": role, "class_id": class_id}
        return render(
            request,
            "users/form.html",
            current,
            status_code=400,
            classes=academics.list_classes(db),
            roles=list(Role),
            error=error.message,
            values=values,
        )
    return render(request, "users/password.html", current, user=user, password=password)


@router.get("/impor")
def import_page(request: Request, current: AdminUser) -> Response:
    return render(request, "users/import.html", current)


@router.get("/impor/template")
def import_template(_current: AdminUser) -> Response:
    return download(importer.build_template(), "template-impor-pengguna.xlsx", XLSX_MEDIA_TYPE)


@router.post("/impor")
def upload_import(request: Request, db: DbSession, current: AdminUser, file: UploadFile) -> Response:
    limit = get_settings().max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise AppError(f"Ukuran file maksimal {get_settings().max_upload_mb} MB.")
    key = importer.save_upload(content)
    try:
        preview = importer.preview(db, key)
    except AppError as error:
        importer.discard_upload(key)
        return render(request, "users/import.html", current, status_code=400, error=error.message)
    return render(request, "users/import.html", current, preview=preview, key=key)


@router.post("/impor/konfirmasi")
def confirm_import(db: DbSession, _current: AdminUser, key: Annotated[str, Form()]) -> Response:
    accounts = importer.confirm(db, key)
    file_name = f"akun-baru-{date.today().isoformat()}.xlsx"
    return download(importer.build_credentials_file(accounts), file_name, XLSX_MEDIA_TYPE)


@router.get("/{user_id}")
def edit_user_page(request: Request, db: DbSession, current: AdminUser, user_id: int) -> Response:
    user = service.get_user(db, user_id)
    school_class = academics.get_student_class(db, user.id)
    return render(
        request, "users/form.html", current, user=user, school_class=school_class, classes=academics.list_classes(db)
    )


@router.post("/{user_id}")
def update_user(
    db: DbSession,
    current: AdminUser,
    user_id: int,
    full_name: Annotated[str, Form()],
    username: Annotated[str, Form()],
    class_id: Annotated[str, Form()] = "",
    is_active: Annotated[bool, Form()] = False,
) -> Response:
    try:
        service.update_user(db, user_id, full_name, username, is_active, _parse_class_id(class_id), current.user)
    except AppError as error:
        db.rollback()
        return redirect(f"/admin/pengguna/{user_id}", error.message)
    return redirect("/admin/pengguna", "Perubahan disimpan.")


@router.post("/{user_id}/reset-password")
def reset_password(request: Request, db: DbSession, current: AdminUser, user_id: int) -> Response:
    user, password = service.reset_password(db, user_id)
    return render(request, "users/password.html", current, user=user, password=password)


@router.post("/{user_id}/hapus")
def delete_user(db: DbSession, current: AdminUser, user_id: int) -> Response:
    try:
        name = service.delete_user(db, user_id, current.user)
    except AppError as error:
        return redirect(f"/admin/pengguna/{user_id}", error.message)
    return redirect("/admin/pengguna", f"Akun {name} dihapus.")
