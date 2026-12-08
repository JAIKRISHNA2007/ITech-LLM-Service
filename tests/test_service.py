import json
import pytest
from fastapi.testclient import TestClient
import main

client = TestClient(main.app)

@pytest.fixture(autouse=True)
def setup(monkeypatch):
    main.cache.clear()
    for name in ("GEMINI", "GROQ", "NVIDIA"):
        monkeypatch.setenv(name + "_API_KEY", "test-only")


def test_chat_fallback_and_cache(monkeypatch):
    calls = []
    async def stream(p, messages):
        calls.append(p.name)
        if p.name == "Gemini":
            raise RuntimeError("quota")
        yield "Hello "
        yield "world"
    monkeypatch.setattr(main, "stream_model", stream)
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.headers["x-provider"] == "Groq"
    assert response.headers["x-cache"] == "MISS"
    assert '"text": "Hello "' in response.text
    assert 'event: done' in response.text
    again = client.post("/chat", json={"message": "Hi"})
    assert again.headers["x-cache"] == "HIT"
    assert calls == ["Gemini", "Groq"]


def test_extract_invalid_json_fallback_and_cache(monkeypatch):
    calls = []
    async def complete(p, messages):
        calls.append(p.name)
        if p.name == "Gemini":
            return "not JSON"
        if p.name == "Groq":
            raise RuntimeError("quota")
        return json.dumps({"name": "Rahul", "amount": 500, "date": "3 Dec"})
    monkeypatch.setattr(main, "complete_model", complete)
    body = {"text": "Rahul paid 500 rupees on 3 Dec"}
    result = client.post("/extract", json=body).json()
    assert result["provider"] == "NVIDIA"
    assert result["data"]["amount"] == 500
    assert result["cached"] is False
    assert client.post("/extract", json=body).json()["cached"] is True
    assert calls == ["Gemini", "Groq", "NVIDIA"]


def test_all_providers_fail(monkeypatch):
    async def stream(p, messages):
        raise RuntimeError("unavailable")
        yield ""
    monkeypatch.setattr(main, "stream_model", stream)
    assert client.post("/chat", json={"message": "Hi"}).status_code == 503


def test_interruption_not_cached(monkeypatch):
    async def stream(p, messages):
        yield "partial"
        raise RuntimeError("connection lost")
    monkeypatch.setattr(main, "stream_model", stream)
    response = client.post("/chat", json={"message": "Hi"})
    assert "event: error" in response.text
    assert ("chat", "Hi") not in main.cache


def test_health_and_validation():
    assert client.get("/health").json()["status"] == "ok"
    assert client.post("/chat", json={"message": ""}).status_code == 422
