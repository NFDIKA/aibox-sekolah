"""Unggah, indeks, dan hapus sumber pengetahuan tutor."""

import logging
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError, NotFoundError
from app.modules.academics.service import LearningScope, list_scopes
from app.modules.ai.base import AIClient
from app.modules.materials.chunker import split_sections
from app.modules.materials.extractor import EXTRACTORS, Section, extract_sections
from app.modules.materials.models import Material, MaterialChunk, MaterialKind, ProcessStatus
from app.modules.materials.retrieval import to_blob
from app.modules.users.models import User

logger = logging.getLogger(__name__)

UNEXPECTED_ERROR = "Terjadi kesalahan saat memproses. Detailnya ada di log server."
TEACHER_ANSWER_LOCATION = "Jawaban guru"


def list_materials(db: Session, teacher: User) -> list[Material]:
    """Semua materi pada mapel dan tingkat yang diajar guru ini, termasuk unggahan rekannya."""
    scope_keys = {scope.key for scope in list_scopes(db, teacher)}
    query = select(Material).options(joinedload(Material.subject)).order_by(Material.created_at.desc())
    return [item for item in db.scalars(query) if f"{item.subject_id}-{item.grade}" in scope_keys]


def count_modules_by_scope(db: Session) -> dict[tuple[int, int], int]:
    """Jumlah modul siap pakai per (mapel, tingkat)."""
    query = (
        select(Material.subject_id, Material.grade, func.count())
        .where(Material.kind == MaterialKind.MODULE, Material.status == ProcessStatus.READY)
        .group_by(Material.subject_id, Material.grade)
    )
    return {(subject_id, grade): amount for subject_id, grade, amount in db.execute(query)}


def get_material(db: Session, teacher: User, material_id: int) -> Material:
    for material in list_materials(db, teacher):
        if material.id == material_id:
            return material
    raise NotFoundError("Materi tidak ditemukan.")


def save_upload(
    db: Session, teacher: User, scope: LearningScope, title: str, file_name: str, content: bytes
) -> Material:
    suffix = Path(file_name).suffix.lower()
    if suffix not in EXTRACTORS:
        raise AppError("Format file harus PDF atau Word (.docx).")
    title = (" ".join(title.split()) or Path(file_name).stem)[:150]
    stored_name = f"{uuid4().hex}{suffix}"
    (get_settings().upload_dir / stored_name).write_bytes(content)
    return _add(db, title, MaterialKind.MODULE, scope.subject_id, scope.grade, teacher.id, stored_name=stored_name)


def add_teacher_answer(db: Session, teacher: User, subject_id: int, grade: int, question: str, answer: str) -> Material:
    """Menyimpan jawaban guru sebagai pengetahuan. Nama siswa sengaja tidak ikut disimpan."""
    text = _teacher_answer_text(question, answer)
    return _add(db, question[:150], MaterialKind.TEACHER_ANSWER, subject_id, grade, teacher.id, text_content=text)


def update_teacher_answer(db: Session, material: Material, question: str, answer: str) -> None:
    """Materi berhenti dipakai sampai isi barunya selesai diindeks."""
    material.text_content = _teacher_answer_text(question, answer)
    restart_indexing(db, material)


def restart_indexing(db: Session, material: Material) -> None:
    material.status, material.error_message = ProcessStatus.PROCESSING, None
    db.commit()


def delete_material(db: Session, material: Material) -> None:
    db.execute(delete(MaterialChunk).where(MaterialChunk.material_id == material.id))
    db.delete(material)
    db.commit()
    if material.stored_name:
        (get_settings().upload_dir / material.stored_name).unlink(missing_ok=True)


def index_material(material_id: int, ai: AIClient) -> None:
    """Pekerjaan latar belakang: membaca, memotong, lalu menghitung vektor materi."""
    with SessionLocal() as db:
        material = db.get(Material, material_id)
        if material is None:
            return
        try:
            _build_index(db, material, ai)
        except AppError as error:
            _mark_failed(db, material_id, error.message)
        except Exception:
            logger.exception("Gagal mengindeks materi %s", material_id)
            _mark_failed(db, material_id, UNEXPECTED_ERROR)


def fail_interrupted_materials(db: Session) -> None:
    """Dipanggil saat aplikasi mulai: proses yang terputus tidak akan pernah selesai sendiri."""
    db.execute(
        update(Material)
        .where(Material.status == ProcessStatus.PROCESSING)
        .values(status=ProcessStatus.FAILED, error_message="Proses terputus. Klik Indeks ulang.")
    )
    db.commit()


def _add(db: Session, title: str, kind: MaterialKind, subject_id: int, grade: int, user_id: int, **source) -> Material:
    material = Material(title=title, kind=kind, subject_id=subject_id, grade=grade, uploaded_by=user_id, **source)
    db.add(material)
    db.commit()
    return material


def _build_index(db: Session, material: Material, ai: AIClient) -> None:
    chunks = split_sections(_load_sections(material))
    vectors = ai.embed([chunk.content for chunk in chunks])
    db.execute(delete(MaterialChunk).where(MaterialChunk.material_id == material.id))
    db.add_all(
        MaterialChunk(
            material_id=material.id, location=chunk.location, content=chunk.content, embedding=to_blob(vector)
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    )
    material.status, material.error_message = ProcessStatus.READY, None
    material.embedding_id = ai.embedding_id
    db.commit()


def _teacher_answer_text(question: str, answer: str) -> str:
    return f"Pertanyaan: {question}\nJawaban: {answer}"


def _load_sections(material: Material) -> list[Section]:
    if material.kind == MaterialKind.TEACHER_ANSWER:
        return [Section(TEACHER_ANSWER_LOCATION, material.text_content or "")]
    return extract_sections(get_settings().upload_dir / (material.stored_name or ""))


def _mark_failed(db: Session, material_id: int, message: str) -> None:
    db.rollback()
    values = {"status": ProcessStatus.FAILED, "error_message": message}
    db.execute(update(Material).where(Material.id == material_id).values(**values))
    db.commit()
