"""Kontrak penyedia AI. Modul lain hanya mengenal kelas ini, bukan Ollama langsung."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal, TypedDict


class ChatMessage(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class AIHealth:
    is_ready: bool
    detail: str


class AIClient(ABC):
    """Penyedia AI baru cukup mengisi lima anggota abstrak di bawah."""

    @property
    @abstractmethod
    def embedding_id(self) -> str:
        """Nama model embedding. Vektor dari model berbeda tidak boleh dibandingkan."""

    @property
    @abstractmethod
    def chat_id(self) -> str:
        """Nama model penjawab, dicatat pada paket soal yang dibuatnya."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Mengubah teks menjadi vektor makna, urutannya sama dengan masukan."""

    @abstractmethod
    def chat(self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None) -> str:
        """Menjawab percakapan. Jika json_schema diisi, hasilnya berupa teks JSON."""

    @abstractmethod
    def health(self) -> AIHealth:
        """Memeriksa kesiapan layanan tanpa menjalankan model."""

    def warm_up(self) -> None:  # noqa: B027  (sengaja boleh tidak diisi)
        """Memuat model ke memori supaya pertanyaan pertama tidak lambat."""
