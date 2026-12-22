"""Impor pengguna dari Excel: baca, periksa tiap baris, lalu simpan yang valid."""

from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.core.security import generate_token, hash_token
from app.modules.academics.models import SchoolClass
from app.modules.users.models import Role, User
from app.modules.users.service import add_user, validate_identity

HEADERS = ["Nama", "Username", "Peran", "Kelas"]
IMPORTABLE_ROLES = {Role.STUDENT, Role.TEACHER}
MAX_ROWS = 2000
NISN_LENGTH = 10


@dataclass
class ImportRow:
    number: int
    full_name: str
    username: str
    role: str
    class_name: str
    class_id: int | None = None
    errors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ImportPreview:
    rows: list[ImportRow]

    @property
    def valid(self) -> list[ImportRow]:
        return [row for row in self.rows if not row.errors]

    @property
    def invalid(self) -> list[ImportRow]:
        return [row for row in self.rows if row.errors]


def build_template() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Pengguna"
    sheet.append(HEADERS)
    sheet.append(["Contoh Siswa", "0081234567", "siswa", "8B"])
    sheet.append(["Contoh Guru", "guru.contoh", "guru", ""])
    _style_sheet(sheet)
    for row in range(2, 502):  # format teks menjaga angka 0 di depan NISN
        sheet.cell(row=row, column=2).number_format = "@"
    return _to_bytes(workbook)


def build_credentials_file(accounts: list[tuple[User, str]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Akun baru"
    sheet.append(["Nama", "Username", "Peran", "Password sementara"])
    for user, password in accounts:
        sheet.append([user.full_name, user.username, user.role, password])
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"  # teks yang diawali "=" tidak dijalankan sebagai rumus
    _style_sheet(sheet)
    return _to_bytes(workbook)


def save_upload(content: bytes) -> str:
    """Menyimpan file sementara dan mengembalikan kunci untuk langkah konfirmasi."""
    key = generate_token()
    _import_path(key).write_bytes(content)
    return key


def discard_upload(key: str) -> None:
    _import_path(key).unlink(missing_ok=True)


def preview(db: Session, key: str) -> ImportPreview:
    path = _import_path(key)
    if not path.exists():
        raise NotFoundError("File impor sudah tidak ada. Unggah ulang.")
    rows = _read_rows(path)
    _validate_rows(db, rows)
    return ImportPreview(rows)


def confirm(db: Session, key: str) -> list[tuple[User, str]]:
    """Memeriksa ulang lalu menyimpan baris yang valid dalam satu transaksi."""
    valid_rows = preview(db, key).valid
    if not valid_rows:
        raise AppError("Tidak ada baris yang bisa diimpor.")
    accounts = [add_user(db, row.full_name, row.username, row.role, row.class_id) for row in valid_rows]
    db.commit()
    discard_upload(key)
    return accounts


def _import_path(key: str) -> Path:
    # Nama file memakai hash, jadi isi kunci tidak pernah menjadi bagian dari path.
    return get_settings().import_dir / f"{hash_token(key)}.xlsx"


def _read_rows(path: Path) -> list[ImportRow]:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, KeyError, ValueError, OSError) as error:
        raise AppError("File tidak bisa dibaca. Pastikan formatnya .xlsx.") from error
    try:
        lines = workbook.active.iter_rows(values_only=True)
        header = [str(value or "").strip().lower() for value in next(lines, ())][: len(HEADERS)]
        if header != [name.lower() for name in HEADERS]:
            raise AppError(f"Judul kolom harus: {', '.join(HEADERS)}. Pakai template yang disediakan.")
        rows = [_parse_line(number, line) for number, line in enumerate(lines, start=2) if any(line)]
    finally:
        workbook.close()
    if len(rows) > MAX_ROWS:
        raise AppError(f"Maksimal {MAX_ROWS} baris per file.")
    return rows


def _parse_line(number: int, line: tuple) -> ImportRow:
    name, username, role, class_name = (tuple(line) + (None,) * len(HEADERS))[: len(HEADERS)]
    role_text = _to_text(role).lower()
    username_text = _to_text(username)
    is_numeric_cell = isinstance(username, int | float)
    if is_numeric_cell and role_text == Role.STUDENT:
        username_text = username_text.zfill(NISN_LENGTH)  # Excel membuang angka 0 di depan
    return ImportRow(number, _to_text(name), username_text, role_text, _to_text(class_name))


def _to_text(value: object) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "" if value is None else str(value).strip()


def _validate_rows(db: Session, rows: list[ImportRow]) -> None:
    class_ids = {name.lower(): id_ for id_, name in db.execute(select(SchoolClass.id, SchoolClass.name))}
    taken = set(db.scalars(select(User.username)))
    seen: set[str] = set()
    for row in rows:
        try:
            row.full_name, row.username = validate_identity(row.full_name, row.username)
        except AppError as error:
            row.errors.append(error.message)
        if row.username in taken:
            row.errors.append("Username sudah dipakai di sistem.")
        if row.username in seen:
            row.errors.append("Username ganda di file ini.")
        if row.role not in IMPORTABLE_ROLES:
            row.errors.append("Peran harus siswa atau guru.")
        if row.role == Role.STUDENT:
            row.class_id = class_ids.get(row.class_name.lower())
            if row.class_id is None:
                row.errors.append(f"Kelas '{row.class_name or '-'}' tidak ditemukan.")
        seen.add(row.username)


def _style_sheet(sheet) -> None:
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for column, width in zip("ABCD", (32, 20, 12, 22), strict=True):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"


def _to_bytes(workbook: Workbook) -> bytes:
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
