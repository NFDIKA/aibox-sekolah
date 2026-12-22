"""Semua pengaturan aplikasi. Nilainya dibaca dari file .env (awalan AIBOX_)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]

# Ambang kemiripan bawaan per penyedia AI. Nilai Ollama wajib dikalibrasi
# dengan `python -m scripts.uji_modul` memakai modul sekolah yang asli.
DEFAULT_MIN_SIMILARITY = {"fake": 0.15, "ollama": 0.50}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_prefix="AIBOX_", extra="ignore")

    # Identitas sekolah
    school_name: str = "SMP Negeri 1 Nusantara"
    assistant_name: str = "Lentera"
    accent_color: str = Field(default="#2563EB", pattern=r"^#[0-9A-Fa-f]{6}$")

    # Penyimpanan
    data_dir: Path = BASE_DIR / "data"
    max_upload_mb: int = 20

    # Sesi login
    session_idle_minutes: int = 30
    cookie_secure: bool = False  # ubah ke true setelah memakai HTTPS
    login_max_attempts: int = 5
    login_lock_minutes: int = 5

    # AI
    ai_provider: Literal["fake", "ollama"] = "fake"
    ollama_url: str = "http://127.0.0.1:11434"
    chat_model: str = "gemma4:e2b"
    embed_model: str = "bge-m3"
    ai_timeout_seconds: int = 600
    ai_max_concurrent: int = 1
    ai_context_tokens: int = 8192
    min_similarity: float | None = None
    top_k: int = 4

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.data_dir / 'aibox.db'}"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def import_dir(self) -> Path:
        return self.data_dir / "imports"

    @property
    def similarity_threshold(self) -> float:
        if self.min_similarity is not None:
            return self.min_similarity
        return DEFAULT_MIN_SIMILARITY[self.ai_provider]

    def ensure_directories(self) -> None:
        for directory in (self.data_dir, self.upload_dir, self.import_dir):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
