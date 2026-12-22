"""Titik masuk aplikasi: merakit modul, penanganan error, dan header keamanan."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.core.config import BASE_DIR
from app.core.database import SessionLocal, create_tables
from app.core.errors import AppError, LoginRequiredError, PasswordChangeRequiredError
from app.core.web import redirect, render
from app.modules.academics.router import router as academics_router
from app.modules.ai.factory import get_ai_client
from app.modules.ai.startup import warm_up_in_background
from app.modules.auth.router import router as auth_router
from app.modules.home.router import router as home_router
from app.modules.inbox.router import router as inbox_router
from app.modules.materials.router import router as materials_router
from app.modules.materials.service import fail_interrupted_materials
from app.modules.quizzes.router import router as quizzes_router
from app.modules.quizzes.service import fail_interrupted_quizzes
from app.modules.tutor.router import router as tutor_router
from app.modules.users.router import router as users_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}
ROUTERS = (
    auth_router,
    home_router,
    users_router,
    academics_router,
    materials_router,
    tutor_router,
    inbox_router,
    quizzes_router,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    create_tables()
    with SessionLocal() as db:
        fail_interrupted_materials(db)
        fail_interrupted_quizzes(db)
    warm_up_in_background(get_ai_client())
    yield


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(LoginRequiredError)
    async def handle_login_required(request: Request, _error: LoginRequiredError) -> Response:
        if _wants_json(request):
            return JSONResponse({"error": "Sesi berakhir. Muat ulang halaman lalu masuk lagi."}, 401)
        return redirect("/login")

    @app.exception_handler(PasswordChangeRequiredError)
    async def handle_password_change(_request: Request, _error: PasswordChangeRequiredError) -> Response:
        return redirect("/akun/password")

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError) -> Response:
        if _wants_json(request):
            return JSONResponse({"error": error.message}, error.status_code)
        return render(request, "error.html", status_code=error.status_code, message=error.message)


def _wants_json(request: Request) -> bool:
    return "application/json" in request.headers.get("accept", "")


def create_app() -> FastAPI:
    app = FastAPI(title="AI Box", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if not request.url.path.startswith("/static"):
            response.headers["Cache-Control"] = "no-store"
        return response

    register_error_handlers(app)
    for router in ROUTERS:
        app.include_router(router)
    return app


app = create_app()
