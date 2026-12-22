"""Alat bantu halaman: render template, pesan sekali tampil, dan unduhan file."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, unquote

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app import __version__
from app.core.config import BASE_DIR, get_settings
from app.core.covers import cover_for

if TYPE_CHECKING:
    from app.modules.auth.dependencies import CurrentUser

FLASH_COOKIE = "aibox_flash"
DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")


def _format_local_time(value: datetime | None) -> str:
    if value is None:
        return "Belum pernah"
    return value.replace(tzinfo=UTC).astimezone().strftime("%d/%m/%Y %H.%M")


templates.env.filters["waktu"] = _format_local_time
templates.env.globals["settings"] = get_settings()
templates.env.globals["app_version"] = __version__
templates.env.globals["cover_for"] = cover_for


def render(
    request: Request,
    template: str,
    current: "CurrentUser | None" = None,
    status_code: int = 200,
    **context: Any,
) -> HTMLResponse:
    flash = request.cookies.get(FLASH_COOKIE)
    context |= {
        "current": current,
        "csrf_token": current.csrf_token if current else "",
        "flash": unquote(flash) if flash else None,
    }
    response = templates.TemplateResponse(request, template, context, status_code=status_code)
    if flash:
        response.delete_cookie(FLASH_COOKIE)
    return response


def redirect(url: str, message: str | None = None) -> RedirectResponse:
    response = RedirectResponse(url, status_code=303)
    if message:
        response.set_cookie(FLASH_COOKIE, quote(message), max_age=60, httponly=True, samesite="lax")
    return response


def download(content: bytes, file_name: str, media_type: str) -> Response:
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(file_name)}"}
    return Response(content, media_type=media_type, headers=headers)
