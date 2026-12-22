"""Semua pengaturan aplikasi. Nilainya dibaca dari file .env (awalan AIBOX_)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]

# Ambang kemiripan bawaan per penyedia AI. Nilai Ollama wajib dikalibrasi
# dengan `python -m scripts.uji_modul` memakai modul sekolah yang asli.
DEFAULT_MIN_SIMILARITY = {"fake": 0.15, "ollama": 0.50}
MIN_CONTRAST = 4.5


def contrast_with_white(color: str) -> float:
    channels = [int(color[start : start + 2], 16) / 255 for start in (1, 3, 5)]
    red, green, blue = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 1.05 / (0.2126 * red + 0.7152 * green + 0.0722 * blue + 0.05)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_prefix="AIBOX_", extra="ignore")

    # Identitas sekolah
    school_name: str = "SMP Negeri 1 Nusantara"
    assistant_name: str = "Lentera"
    brand_color: str = Field(default="#17704A", pattern=r"^#[0-9A-Fa-f]{6}$")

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
    ai_keep_alive: str = "30m"  # lama model tetap di memori setelah dipakai
    min_similarity: float | None = None
    top_k: int = 4

    @field_validator("brand_color")
    @classmethod
    def _require_readable_brand(cls, value: str) -> str:
        """Tulisan putih di atas warna sekolah harus tetap terbaca (WCAG AA)."""
        if contrast_with_white(value) < MIN_CONTRAST:
            raise ValueError("AIBOX_BRAND_COLOR terlalu terang. Pilih warna yang lebih gelap.")
        return value

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path}"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "aibox.db"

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
