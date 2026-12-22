"""Aturan pengelolaan akun pengguna (CRUD)."""

import re
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.core.security import generate_password, hash_password
from app.modules.academics import service as academics
from app.modules.academics.models import Enrollment, SchoolClass
from app.modules.auth.service import end_all_sessions
from app.modules.users.models import Role, User

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]{3,60}$")
PAGE_SIZE = 25


@dataclass(frozen=True)
class UserPage:
    rows: list[tuple[User, str | None]]  # pengguna dan nama kelasnya
    total: int
    page: int

    @property
    def page_count(self) -> int:
        return max(1, -(-self.total // PAGE_SIZE))


def list_users(db: Session, search: str = "", role: str = "", page: int = 1) -> UserPage:
    query = (
        select(User, SchoolClass.name)
        .outerjoin(Enrollment, (Enrollment.student_id == User.id) & Enrollment.is_active)
        .outerjoin(SchoolClass, SchoolClass.id == Enrollment.class_id)
    )
    if search.strip():
        term = search.strip()
        query = query.where(
            or_(User.full_name.icontains(term, autoescape=True), User.username.contains(term, autoescape=True))
        )
    if role in set(Role):
        query = query.where(User.role == role)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    page = max(1, page)
    rows = db.execute(query.order_by(User.full_name).limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE))
    return UserPage(rows=[(user, class_name) for user, class_name in rows], total=total, page=page)


def count_by_role(db: Session) -> dict[str, int]:
    rows = db.execute(select(User.role, func.count()).where(User.is_active).group_by(User.role))
    return dict(rows.all())


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Pengguna tidak ditemukan.")
    return user


def validate_identity(full_name: str, username: str) -> tuple[str, str]:
    full_name, username = " ".join(full_name.split()), username.strip()
    if not full_name:
        raise AppError("Nama wajib diisi.")
    if len(full_name) > 120:
        raise AppError("Nama maksimal 120 karakter.")
    if not USERNAME_PATTERN.match(username):
        raise AppError("Username 3-60 karakter: huruf, angka, titik, garis bawah, atau strip.")
    return full_name, username


def create_user(db: Session, full_name: str, username: str, role: str, class_id: int | None = None) -> tuple[User, str]:
    """Membuat akun dan mengembalikan password sementaranya (hanya tersedia sekali)."""
    if role not in set(Role):
        raise AppError("Peran tidak dikenal.")
    full_name, username = validate_identity(full_name, username)
    _ensure_username_free(db, username)
    if role == Role.STUDENT and class_id is None:
        raise AppError("Kelas wajib dipilih untuk siswa.")
    user, password = add_user(db, full_name, username, role, class_id)
    db.commit()
    return user, password


def add_user(db: Session, full_name: str, username: str, role: str, class_id: int | None) -> tuple[User, str]:
    """Menambah akun yang datanya sudah tervalidasi. Pemanggil yang commit."""
    password = generate_password()
    user = User(full_name=full_name, username=username, role=role, password_hash=hash_password(password))
    db.add(user)
    db.flush()
    if role == Role.STUDENT and class_id is not None:
        academics.place_student(db, user.id, class_id)
    return user, password


def update_user(
    db: Session, user_id: int, full_name: str, username: str, is_active: bool, class_id: int | None, actor: User
) -> None:
    """Peran sengaja tidak bisa diubah: riwayat siswa dan guru berbeda jenisnya."""
    user = get_user(db, user_id)
    if user.id == actor.id and not is_active:
        raise AppError("Anda tidak bisa menonaktifkan akun sendiri.")
    full_name, username = validate_identity(full_name, username)
    if username != user.username:
        _ensure_username_free(db, username)
    if user.role == Role.STUDENT:
        if class_id is None:
            raise AppError("Kelas wajib dipilih untuk siswa.")
        academics.place_student(db, user.id, class_id)
    user.full_name, user.username, user.is_active = full_name, username, is_active
    if not is_active:
        end_all_sessions(db, user.id)
    db.commit()


def reset_password(db: Session, user_id: int) -> tuple[User, str]:
    user = get_user(db, user_id)
    password = generate_password()
    user.password_hash = hash_password(password)
    user.must_change_password = True
    end_all_sessions(db, user.id)
    db.commit()
    return user, password


def delete_user(db: Session, user_id: int, actor: User) -> str:
    """Hanya akun tanpa riwayat yang bisa dihapus. Selain itu cukup dinonaktifkan."""
    user = get_user(db, user_id)
    if user.id == actor.id:
        raise AppError("Anda tidak bisa menghapus akun sendiri.")
    try:
        end_all_sessions(db, user.id)
        academics.remove_enrollments(db, user.id)
        db.delete(user)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise AppError("Akun ini punya riwayat belajar atau mengajar. Nonaktifkan saja akunnya.") from error
    return user.full_name


def _ensure_username_free(db: Session, username: str) -> None:
    if db.scalar(select(User.id).where(User.username == username)):
        raise AppError("Username sudah dipakai pengguna lain.")
