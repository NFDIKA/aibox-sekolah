"""AI tiruan untuk pengembangan dan tes: cepat, tanpa model, hasilnya selalu sama.

Kemiripan dihitung dari kata yang sama, dan jawabannya hanya kutipan modul.
Jangan dipakai untuk menilai kualitas jawaban.
"""

import json
import math
import re
import zlib
from collections import Counter
from typing import Any

from app.modules.ai.base import AIClient, AIHealth, ChatMessage

FAKE_CHAT_ID = "ai-tiruan"
DIMENSIONS = 2048
STOPWORDS = {
    "yang",
    "dan",
    "di",
    "ke",
    "dari",
    "untuk",
    "pada",
    "adalah",
    "itu",
    "ini",
    "dengan",
    "atau",
    "apa",
    "bagaimana",
    "mengapa",
    "kenapa",
    "siapa",
    "kapan",
    "dimana",
    "jelaskan",
    "sebutkan",
    "oleh",
    "dalam",
    "sebagai",
    "juga",
    "akan",
    "bisa",
    "dapat",
    "tidak",
    "saya",
    "aku",
    "kamu",
    "tolong",
    "ya",
    "lalu",
    "serta",
    "para",
    "secara",
    "karena",
    "agar",
    "maka",
    "jadi",
    "kelas",
}
WORD = re.compile(r"[a-zA-Z]{3,}")
SENTENCE = re.compile(r"[^.!?\n]+[.!?]")
MATERIAL_BLOCK = re.compile(r"<materi>(.*?)</materi>", re.DOTALL)
OPTION_LETTERS = "ABCD"


def _keywords(text: str) -> list[str]:
    return [word for word in WORD.findall(text.lower()) if word not in STOPWORDS]


class FakeAIClient(AIClient):
    embedding_id = "fake-kata-kunci"
    chat_id = FAKE_CHAT_ID

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def chat(self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None) -> str:
        prompt = messages[-1]["content"]
        sentences = self._material_sentences(prompt)
        if json_schema is not None:
            return self._build_questions(prompt, sentences)
        question = set(_keywords(MATERIAL_BLOCK.sub("", prompt)))
        ranked = sorted(sentences, key=lambda text: -len(question & set(_keywords(text))))
        return "[AI tiruan] " + " ".join(ranked[:3])

    def health(self) -> AIHealth:
        return AIHealth(True, "AI tiruan aktif. Jawaban hanya kutipan modul.")

    @staticmethod
    def _embed_one(text: str) -> list[float]:
        vector = [0.0] * DIMENSIONS
        for word, count in Counter(_keywords(text)).items():
            vector[zlib.crc32(word.encode()) % DIMENSIONS] += 1 + math.log(count)
        length = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / length for value in vector]

    @staticmethod
    def _material_sentences(prompt: str) -> list[str]:
        block = MATERIAL_BLOCK.search(prompt)
        found = SENTENCE.findall(block.group(1)) if block else []
        return [sentence.strip() for sentence in found if len(_keywords(sentence)) >= 4]

    @staticmethod
    def _build_questions(prompt: str, sentences: list[str]) -> str:
        """Membuat soal isian rumpang dari kalimat modul."""
        amount = int(re.search(r"Jumlah soal: (\d+)", prompt).group(1))
        is_multiple_choice = "Jenis soal: pilihan ganda" in prompt
        used = prompt.split("Soal yang sudah ada:")[-1] if "Soal yang sudah ada:" in prompt else ""
        vocabulary = sorted({word for sentence in sentences for word in _keywords(sentence) if len(word) > 5})
        questions = []
        for sentence in sentences:
            answer = max(_keywords(sentence), key=len)
            text = "Lengkapi: " + re.sub(answer, "…", sentence, count=1, flags=re.IGNORECASE)
            distractors = [word for word in vocabulary if word != answer][:3]
            if text in used or len(distractors) < 3:
                continue
            position = len(questions) % len(OPTION_LETTERS)
            options = [*distractors[:position], answer, *distractors[position:]]
            questions.append(
                {
                    "prompt": text,
                    "options": options if is_multiple_choice else [],
                    "answer": OPTION_LETTERS[position] if is_multiple_choice else answer,
                    "explanation": sentence,
                }
            )
            if len(questions) == amount:
                break
        return json.dumps({"questions": questions}, ensure_ascii=False)
