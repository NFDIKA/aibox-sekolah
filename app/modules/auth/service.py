"""Aturan login, sesi, dan penggantian password."""

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.errors import AppError
from app.core.security import (
    MIN_PASSWORD_LENGTH,
    LoginLimiter,
    generate_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.auth.models import UserSession
from app.modules.users.models import User

_settings = get_settings()
login_limiter = LoginLimiter(_settings.login_max_attempts, _settings.login_lock_minutes * 60)
# Dipakai saat username tidak ada, agar lama prosesnya sama dan tidak bisa ditebak.
_DUMMY_HASH = hash_password("tidak-dipakai")


def login(db: Session, username: str, password: str, ip_address: str) -> str:
    """Memeriksa akun lalu mengembalikan token sesi baru."""
    username = username.strip()
    key = f"{username.lower()}|{ip_address}"
    if login_limiter.is_locked(key):
        raise AppError(f"Terlalu banyak percobaan. Coba lagi {_settings.login_lock_minutes} menit lagi.")

    user = db.scalar(select(User).where(User.username == username))
    is_valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not is_valid or not user.is_active:
        login_limiter.record_failure(key)
        raise AppError("Username atau password salah.")

    login_limiter.reset(key)
    user.last_login_at = utcnow()
    return create_session(db, user)


def create_session(db: Session, user: User) -> str:
    _delete_expired_sessions(db)
    token = generate_token()
    db.add(UserSession(token_hash=hash_token(token), csrf_token=generate_token(), user_id=user.id))
    db.commit()
    return token


def find_session(db: Session, token: str) -> UserSession | None:
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is None or not session.user.is_active or session.last_seen_at < _idle_cutoff():
        return None
    # Tidak perlu menulis ke database pada setiap permintaan.
    if utcnow() - session.last_seen_at > timedelta(minutes=1):
        session.last_seen_at = utcnow()
        db.commit()
    return session


def logout(db: Session, session: UserSession) -> None:
    db.delete(session)
    db.commit()


def end_all_sessions(db: Session, user_id: int) -> None:
    """Dipanggil saat password direset atau akun dinonaktifkan. Pemanggil yang commit."""
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))


def change_password(db: Session, user: User, current: str, new: str, confirmation: str) -> str:
    """Mengganti password, menutup semua sesi lama, dan membuka sesi baru."""
    if not verify_password(current, user.password_hash):
        raise AppError("Password saat ini salah.")
    if len(new) < MIN_PASSWORD_LENGTH:
        raise AppError(f"Password baru minimal {MIN_PASSWORD_LENGTH} karakter.")
    if new != confirmation:
        raise AppError("Konfirmasi password tidak sama.")
    if new == current:
        raise AppError("Password baru harus berbeda dari password saat ini.")
    user.password_hash = hash_password(new)
    user.must_change_password = False
    end_all_sessions(db, user.id)
    return create_session(db, user)


def _idle_cutoff():
    return utcnow() - timedelta(minutes=_settings.session_idle_minutes)


def _delete_expired_sessions(db: Session) -> None:
    db.execute(delete(UserSession).where(UserSession.last_seen_at < _idle_cutoff()))
