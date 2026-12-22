"""Mencari potongan modul yang paling dekat maknanya dengan pertanyaan."""

from dataclasses import dataclass

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ai.base import AIClient
from app.modules.materials.models import Material, MaterialChunk, ProcessStatus

VECTOR_TYPE = np.float32


@dataclass(frozen=True)
class SearchHit:
    title: str
    location: str
    content: str
    score: float


def to_blob(vector: list[float]) -> bytes:
    """Menyimpan vektor dengan panjang 1, sehingga kemiripan cukup dihitung dengan perkalian titik."""
    array = np.asarray(vector, dtype=VECTOR_TYPE)
    length = float(np.linalg.norm(array))
    return (array / length if length else array).tobytes()


def search(db: Session, ai: AIClient, query: str, subject_id: int, grade: int, top_k: int) -> list[SearchHit]:
    """Mengembalikan hasil terurut dari yang paling mirip, tanpa menyaring skornya."""
    rows = db.execute(
        select(Material.title, MaterialChunk.location, MaterialChunk.content, MaterialChunk.embedding)
        .join(Material, Material.id == MaterialChunk.material_id)
        .where(
            Material.subject_id == subject_id,
            Material.grade == grade,
            Material.status == ProcessStatus.READY,
            Material.embedding_id == ai.embedding_id,
        )
    ).all()
    if not rows:
        return []
    matrix = np.stack([np.frombuffer(row.embedding, dtype=VECTOR_TYPE) for row in rows])
    query_vector = np.frombuffer(to_blob(ai.embed([query])[0]), dtype=VECTOR_TYPE)
    scores = matrix @ query_vector
    best = np.argsort(scores)[::-1][:top_k]
    return [SearchHit(rows[i].title, rows[i].location, rows[i].content, float(scores[i])) for i in best]
