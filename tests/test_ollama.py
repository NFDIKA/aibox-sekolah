"""Menguji penghubung Ollama dengan server tiruan, tanpa memasang Ollama."""

import json

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AIUnavailableError
from app.modules.ai.ollama import OllamaClient

SETTINGS = Settings(_env_file=None, ai_provider="ollama", chat_model="model-obrolan", embed_model="model-vektor")


def make_client(handler) -> OllamaClient:
    return OllamaClient(SETTINGS, transport=httpx.MockTransport(handler))


def test_embedding_dikirim_bertahap_dan_urut():
    sizes = []

    def handler(request):
        texts = json.loads(request.content)["input"]
        sizes.append(len(texts))
        return httpx.Response(200, json={"embeddings": [[float(text)] for text in texts]})

    vectors = make_client(handler).embed([str(number) for number in range(20)])
    assert sizes == [16, 4]
    assert vectors == [[float(number)] for number in range(20)]


def test_chat_mengirim_model_dan_format_json():
    def handler(request):
        body = json.loads(request.content)
        assert (body["model"], body["stream"], body["format"]) == ("model-obrolan", False, {"type": "object"})
        return httpx.Response(200, json={"message": {"content": " {} "}})

    assert make_client(handler).chat([{"role": "user", "content": "hai"}], {"type": "object"}) == "{}"


@pytest.mark.parametrize(
    ("error", "message"),
    [(httpx.ConnectError("mati"), "belum aktif"), (httpx.ReadTimeout("lama"), "terlalu lama")],
)
def test_gangguan_menjadi_pesan_yang_jelas(error, message):
    def handler(_request):
        raise error

    with pytest.raises(AIUnavailableError, match=message):
        make_client(handler).embed(["x"])


def test_status_menyebut_model_yang_kurang():
    def handler(_request):
        return httpx.Response(200, json={"models": [{"name": "model-vektor:latest"}]})

    health = make_client(handler).health()
    assert not health.is_ready
    assert "ollama pull model-obrolan" in health.detail
