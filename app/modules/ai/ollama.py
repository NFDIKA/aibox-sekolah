"""Penghubung ke Ollama yang berjalan di komputer ini atau di jaringan lokal."""

import logging
from threading import BoundedSemaphore
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import AIUnavailableError
from app.modules.ai.base import AIClient, AIHealth, ChatMessage

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 16
HEALTH_TIMEOUT_SECONDS = 3
TEMPERATURE = 0.2


class OllamaClient(AIClient):
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self._settings = settings
        self._http = httpx.Client(
            base_url=settings.ollama_url,
            timeout=httpx.Timeout(settings.ai_timeout_seconds, connect=5),
            transport=transport,
            trust_env=False,  # alamat lokal tidak boleh lewat proxy
        )
        # Laptop kewalahan bila banyak jawaban dibuat bersamaan, jadi sisanya mengantre.
        self._chat_slots = BoundedSemaphore(settings.ai_max_concurrent)

    @property
    def embedding_id(self) -> str:
        return self._settings.embed_model

    @property
    def chat_id(self) -> str:
        return self._settings.chat_model

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = texts[start : start + EMBED_BATCH_SIZE]
            data = self._post("/api/embed", self._payload(self._settings.embed_model, input=batch))
            vectors.extend(data["embeddings"])
        return vectors

    def chat(self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None) -> str:
        payload = self._chat_payload(messages)
        if json_schema is not None:
            payload["format"] = json_schema
        with self._chat_slots:
            data = self._post("/api/chat", payload)
        return data["message"]["content"].strip()

    def warm_up(self) -> None:
        self.embed(["pemanasan"])
        # Percakapan kosong hanya memuat model. Opsinya harus sama dengan chat(), jika tidak modelnya dimuat dua kali.
        with self._chat_slots:
            self._post("/api/chat", self._chat_payload([]))

    def health(self) -> AIHealth:
        try:
            response = self._http.get("/api/tags", timeout=HEALTH_TIMEOUT_SECONDS)
            response.raise_for_status()
        except httpx.HTTPError:
            return AIHealth(False, "Ollama tidak merespons. Jalankan aplikasi Ollama terlebih dahulu.")
        installed = {model["name"].removesuffix(":latest") for model in response.json().get("models", [])}
        required = (self._settings.chat_model, self._settings.embed_model)
        missing = [name for name in required if name.removesuffix(":latest") not in installed]
        if missing:
            return AIHealth(False, "Model belum terpasang. Jalankan: ollama pull " + ", ".join(missing))
        return AIHealth(True, f"Ollama siap dengan model {self._settings.chat_model}.")

    def _chat_payload(self, messages: list[ChatMessage]) -> dict[str, Any]:
        return self._payload(
            self._settings.chat_model,
            messages=messages,
            stream=False,
            think=False,  # mode berpikir terlalu lambat untuk laptop tanpa GPU
            options={"temperature": TEMPERATURE, "num_ctx": self._settings.ai_context_tokens},
        )

    def _payload(self, model: str, **content: Any) -> dict[str, Any]:
        return {"model": model, "keep_alive": self._settings.ai_keep_alive, **content}

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._http.post(path, json=payload)
            response.raise_for_status()
        except httpx.TimeoutException as error:
            raise AIUnavailableError("AI terlalu lama menjawab. Coba lagi atau pakai model lebih kecil.") from error
        except httpx.HTTPStatusError as error:
            logger.error("Ollama menolak %s: %s", path, error.response.text[:500])
            raise AIUnavailableError("AI menolak permintaan. Periksa log dan nama modelnya.") from error
        except httpx.HTTPError as error:
            raise AIUnavailableError("AI belum aktif. Hubungi admin sekolah.") from error
        return response.json()
