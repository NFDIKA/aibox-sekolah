"""Merapikan jawaban mentah AI sebelum disimpan dan ditampilkan."""

import re

from app.modules.tutor.prompts import NOT_FOUND_MARKER

GREETING = re.compile(r"^(halo|hai|hallo)\b[^.!?\n]{0,60}[.!]\s*", re.IGNORECASE)
CLOSING_QUESTION = re.compile(r"^(?P<body>.*[.!?:])\s+(?P<closing>[^.!?\n]+\?)$", re.DOTALL)


def interpret(raw: str, assistant: str) -> str | None:
    """Jawaban yang siap dibaca siswa, atau None bila AI menyatakan materinya tidak ada."""
    if NOT_FOUND_MARKER in raw:
        return None
    return _remove_opening(raw.strip(), assistant) or None


def split_closing_question(answer: str) -> tuple[str, str]:
    """Memisahkan pertanyaan pancingan di akhir supaya bisa ditonjolkan."""
    match = CLOSING_QUESTION.match(answer.strip())
    return (match["body"].strip(), match["closing"].strip()) if match else (answer, "")


def _remove_opening(text: str, assistant: str) -> str:
    """Model kecil sering menyapa dan memperkenalkan diri di setiap jawaban walau sudah dilarang."""
    introduction = re.compile(rf"^(saya|aku)( adalah)? {re.escape(assistant)}\b[^.!?\n]*[.!]\s*", re.IGNORECASE)
    trimmed = introduction.sub("", GREETING.sub("", text, count=1), count=1)
    return trimmed or text
