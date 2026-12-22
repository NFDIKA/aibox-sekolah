"""Menyiapkan model AI di latar belakang saat aplikasi dinyalakan."""

import logging
import time
from threading import Thread

from app.core.errors import AppError
from app.modules.ai.base import AIClient

logger = logging.getLogger(__name__)


def warm_up_in_background(ai: AIClient) -> None:
    """Tidak menahan aplikasi: halaman web tetap bisa dibuka selama model dimuat."""
    Thread(target=_warm_up, args=(ai,), name="pemanasan-ai", daemon=True).start()


def _warm_up(ai: AIClient) -> None:
    started = time.perf_counter()
    try:
        ai.warm_up()
    except AppError as error:
        logger.warning("Model AI belum siap: %s", error.message)
    except Exception:
        logger.exception("Gagal menyiapkan model AI")
    else:
        logger.info("Model AI siap dalam %.0f detik", time.perf_counter() - started)
