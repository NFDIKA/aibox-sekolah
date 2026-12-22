from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import Response

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.web import redirect, render
from app.modules.auth import service
from app.modules.auth.dependencies import SESSION_COOKIE, DbSession, LoggedIn, verify_csrf

router = APIRouter()


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", secure=get_settings().cookie_secure)


@router.get("/login")
def login_page(request: Request) -> Response:
    return render(request, "auth/login.html")


@router.post("/login")
def login(
    request: Request, db: DbSession, username: Annotated[str, Form()], password: Annotated[str, Form()]
) -> Response:
    ip_address = request.client.host if request.client else "-"
    try:
        token = service.login(db, username, password, ip_address)
    except AppError as error:
        return render(request, "auth/login.html", status_code=400, error=error.message, username=username)
    response = redirect("/")
    _set_session_cookie(response, token)
    return response


@router.post("/logout", dependencies=[Depends(verify_csrf)])
def logout(db: DbSession, current: LoggedIn) -> Response:
    service.logout(db, current.session)
    response = redirect("/login", "Anda sudah keluar.")
    response.delete_cookie(SESSION_COOKIE)
    return response


@router.get("/akun/password")
def password_page(request: Request, current: LoggedIn) -> Response:
    return render(request, "auth/password.html", current)


@router.post("/akun/password", dependencies=[Depends(verify_csrf)])
def change_password(
    request: Request,
    db: DbSession,
    current: LoggedIn,
    current_password: Annotated[str, Form()],
    new_password: Annotated[str, Form()],
    confirmation: Annotated[str, Form()],
) -> Response:
    try:
        token = service.change_password(db, current.user, current_password, new_password, confirmation)
    except AppError as error:
        return render(request, "auth/password.html", current, status_code=400, error=error.message)
    response = redirect("/", "Password berhasil diganti.")
    _set_session_cookie(response, token)
    return response
