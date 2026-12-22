"""Memilih penyedia AI sesuai pengaturan AIBOX_AI_PROVIDER."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.core.config import get_settings
from app.modules.ai.base import AIClient
from app.modules.ai.fake import FakeAIClient
from app.modules.ai.ollama import OllamaClient


@lru_cache
def get_ai_client() -> AIClient:
    settings = get_settings()
    if settings.ai_provider == "ollama":
        return OllamaClient(settings)
    return FakeAIClient()


AI = Annotated[AIClient, Depends(get_ai_client)]
