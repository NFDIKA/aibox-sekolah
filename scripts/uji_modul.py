"""Menguji kualitas dan kecepatan tutor terhadap satu modul.

    python -m scripts.uji_modul modul.pdf pertanyaan.csv hasil.csv

Isi pertanyaan.csv: kolom `pertanyaan` dan `ada_di_modul` (ya/tidak).
Hasilnya dipakai untuk menentukan AIBOX_MIN_SIMILARITY dan untuk dinilai guru.
"""

import argparse
import csv
import time
from pathlib import Path

import numpy as np

from app.core.config import get_settings
from app.core.errors import AppError
from app.modules.ai.factory import get_ai_client
from app.modules.materials.chunker import split_sections
from app.modules.materials.extractor import extract_sections
from app.modules.materials.retrieval import VECTOR_TYPE, SearchHit, to_blob
from app.modules.tutor.answers import interpret
from app.modules.tutor.models import TutorMode
from app.modules.tutor.prompts import build_messages

COLUMNS = ["pertanyaan", "ada_di_modul", "skor_tertinggi", "lolos_ambang", "tutor_menjawab", "detik", "jawaban"]


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Uji tutor terhadap satu modul")
    parser.add_argument("modul", type=Path)
    parser.add_argument("pertanyaan", type=Path)
    parser.add_argument("hasil", type=Path)
    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    try:
        results = run(arguments.modul, arguments.pertanyaan)
    except AppError as error:
        raise SystemExit(f"Gagal: {error.message}") from error
    with arguments.hasil.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, COLUMNS)
        writer.writeheader()
        writer.writerows(results)
    print_summary(results)


def run(module_path: Path, question_path: Path) -> list[dict]:
    ai = get_ai_client()
    chunks = split_sections(extract_sections(module_path))
    print("Memuat model AI…")
    ai.warm_up()  # supaya waktu pertanyaan pertama tidak ikut menghitung pemuatan model
    print(f"Mengindeks {len(chunks)} potongan…")
    matrix = _to_matrix(ai.embed([chunk.content for chunk in chunks]))
    with question_path.open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    results = []
    for number, row in enumerate(rows, start=1):
        print(f"[{number}/{len(rows)}] {row['pertanyaan']}")
        results.append(_test_question(ai, module_path.stem, chunks, matrix, row))
    return results


def _test_question(ai, title: str, chunks, matrix: np.ndarray, row: dict) -> dict:
    settings = get_settings()
    started = time.perf_counter()
    scores = matrix @ _to_matrix(ai.embed([row["pertanyaan"]]))[0]
    best = np.argsort(scores)[::-1][: settings.top_k]
    hits = [SearchHit(title, chunks[i].location, chunks[i].content, float(scores[i])) for i in best]
    relevant = [hit for hit in hits if hit.score >= settings.similarity_threshold]
    answer = ""
    if relevant:
        answer = ai.chat(
            build_messages(
                assistant=settings.assistant_name,
                school=settings.school_name,
                scope=title,
                mode=TutorMode.GUIDED,
                question=row["pertanyaan"],
                hits=relevant,
                history=[],
            )
        )
    final_answer = interpret(answer, settings.assistant_name) if answer else None
    return {
        "pertanyaan": row["pertanyaan"],
        "ada_di_modul": row["ada_di_modul"].strip().lower(),
        "skor_tertinggi": f"{hits[0].score:.3f}",
        "lolos_ambang": "ya" if relevant else "tidak",
        "tutor_menjawab": "ya" if final_answer else "tidak",
        "detik": f"{time.perf_counter() - started:.1f}",
        "jawaban": final_answer or answer,
    }


def _to_matrix(vectors: list[list[float]]) -> np.ndarray:
    return np.stack([np.frombuffer(to_blob(vector), dtype=VECTOR_TYPE) for vector in vectors])


def print_summary(results: list[dict]) -> None:
    if not results:
        print("Tidak ada pertanyaan yang diuji.")
        return
    correct = sum(row["ada_di_modul"] == row["tutor_menjawab"] for row in results)
    average = sum(float(row["detik"]) for row in results) / len(results)
    print(f"\nKeputusan menjawab atau menolak yang tepat: {correct} dari {len(results)}")
    print(f"Rata-rata waktu: {average:.1f} detik per pertanyaan")
    for label in ("ya", "tidak"):
        scores = [float(row["skor_tertinggi"]) for row in results if row["ada_di_modul"] == label]
        if scores:
            print(f"Skor saat ada_di_modul={label}: {min(scores):.3f} sampai {max(scores):.3f}")
    print("Isi jawabannya tetap perlu dinilai guru.")


if __name__ == "__main__":
    main()
