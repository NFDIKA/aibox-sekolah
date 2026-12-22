"""Membuat akun admin pertama: python -m scripts.buat_admin"""

from app.core.database import SessionLocal, create_tables
from app.core.errors import AppError
from app.modules.users.models import Role
from app.modules.users.service import create_user


def main() -> None:
    create_tables()
    full_name = input("Nama lengkap admin: ")
    username = input("Username admin: ")
    with SessionLocal() as db:
        try:
            user, password = create_user(db, full_name, username, Role.ADMIN)
        except AppError as error:
            raise SystemExit(f"Gagal: {error.message}") from error
    print(f"\nAkun dibuat.\nUsername          : {user.username}\nPassword sementara: {password}")
    print("Password ini wajib diganti saat login pertama.")


if __name__ == "__main__":
    main()
