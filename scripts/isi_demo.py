"""Mengisi data contoh untuk mencoba aplikasi: python -m scripts.isi_demo

Semua akun demo memakai password yang sama dan mudah ditebak.
Jangan jalankan skrip ini di AI Box yang dipakai sekolah.
"""

from pathlib import Path

from sqlalchemy import select

from app.core.database import SessionLocal, create_tables
from app.core.security import hash_password
from app.modules.academics import service as academics
from app.modules.ai.factory import get_ai_client
from app.modules.materials.models import Material
from app.modules.materials.service import index_material, save_upload
from app.modules.users.models import Role, User
from app.modules.users.service import create_user

DEMO_PASSWORD = "demo12345"
SAMPLE_MODULE = Path(__file__).parent / "contoh" / "modul-ipa-fotosintesis.docx"
CLASSES = [("8A", 8), ("8B", 8)]
SUBJECTS = ["IPA", "Matematika"]
TEACHERS = [("Dimas Hidayat", "guru.dimas"), ("Andi Wijaya", "guru.andi")]
STUDENTS = [
    ("Raka Pratama", "0081234567", "8B"),
    ("Nadia Putri", "0081234568", "8B"),
    ("Dewi Anjani", "0081234569", "8A"),
]
TEACHINGS = [("guru.dimas", "IPA", "8A"), ("guru.dimas", "IPA", "8B"), ("guru.andi", "Matematika", "8B")]


def main() -> None:
    create_tables()
    with SessionLocal() as db:
        if db.scalar(select(User.id).limit(1)):
            raise SystemExit("Database sudah berisi pengguna. Skrip demo dibatalkan.")
        for name, grade in CLASSES:
            academics.add_class(db, name, grade)
        for name in SUBJECTS:
            academics.add_subject(db, name)
        class_ids = {item.name: item.id for item in academics.list_classes(db)}
        subject_ids = {item.name: item.id for item in academics.list_subjects(db)}

        users = [create_user(db, "Rina Maharani", "admin", Role.ADMIN)[0]]
        users += [create_user(db, name, username, Role.TEACHER)[0] for name, username in TEACHERS]
        users += [
            create_user(db, name, username, Role.STUDENT, class_ids[class_name])[0]
            for name, username, class_name in STUDENTS
        ]
        for user in users:
            user.password_hash, user.must_change_password = hash_password(DEMO_PASSWORD), False
        db.commit()

        by_username = {user.username: user for user in users}
        for username, subject, class_name in TEACHINGS:
            academics.add_teaching(db, by_username[username].id, class_ids[class_name], subject_ids[subject])

        teacher = by_username["guru.dimas"]
        scope = academics.get_scope(db, teacher, f"{subject_ids['IPA']}-8")
        material = save_upload(
            db, teacher, scope, "Modul contoh: Fotosintesis", SAMPLE_MODULE.name, SAMPLE_MODULE.read_bytes()
        )
        index_material(material.id, get_ai_client())
        db.expire_all()
        status = db.get(Material, material.id)

    print("Data demo siap. Username: admin, guru.dimas, guru.andi, 0081234567 (siswa).")
    print(f"Password semua akun demo: {DEMO_PASSWORD}")
    print(f"Modul contoh: {status.status} {status.error_message or ''}")


if __name__ == "__main__":
    main()
