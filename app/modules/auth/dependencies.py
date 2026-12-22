"""Penjaga pintu setiap halaman: siapa yang masuk, perannya, dan asal formulirnya."""

import hmac
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ForbiddenError, LoginRequiredError, PasswordChangeRequiredError
from app.modules.auth.models import UserSession
from app.modules.auth.service import find_session
from app.modules.users.models import Role, User

SESSION_COOKIE = "aibox_session"
SAFE_METHODS = {"GET", "HEAD"}

DbSession = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class CurrentUser:
    user: User
    session: UserSession

    @property
    def csrf_token(self) -> str:
        return self.session.csrf_token


def get_logged_in(request: Request, db: DbSession) -> CurrentUser:
    """Pengguna yang sudah masuk, termasuk yang masih wajib mengganti password."""
    token = request.cookies.get(SESSION_COOKIE)
    session = find_session(db, token) if token else None
    if session is None:
        raise LoginRequiredError
    return CurrentUser(user=session.user, session=session)


LoggedIn = Annotated[CurrentUser, Depends(get_logged_in)]


async def verify_csrf(request: Request, current: LoggedIn) -> None:
    """Menolak formulir yang dikirim dari situs lain."""
    if request.method in SAFE_METHODS:
        return
    form = await request.form()
    token = str(form.get("csrf_token", ""))
    if not hmac.compare_digest(token, current.csrf_token):
        raise ForbiddenError("Formulir kedaluwarsa. Muat ulang halaman lalu coba lagi.")


def get_ready_user(current: LoggedIn) -> CurrentUser:
    if current.user.must_change_password:
        raise PasswordChangeRequiredError
    return current


def require_role(*roles: Role):
    def check(current: Annotated[CurrentUser, Depends(get_ready_user)]) -> CurrentUser:
        if current.user.role not in roles:
            raise ForbiddenError("Halaman ini tidak tersedia untuk peran Anda.")
        return current

    return check


ReadyUser = Annotated[CurrentUser, Depends(get_ready_user)]
AdminUser = Annotated[CurrentUser, Depends(require_role(Role.ADMIN))]
TeacherUser = Annotated[CurrentUser, Depends(require_role(Role.TEACHER))]
StudentUser = Annotated[CurrentUser, Depends(require_role(Role.STUDENT))]
LearnerUser = Annotated[CurrentUser, Depends(require_role(Role.STUDENT, Role.TEACHER))]
