"""Offline tests for app.py -- the Claude client is replaced by a fake, so no API key or network is used.

    pip install -r requirements.txt && pytest -q
"""
from __future__ import annotations

import json
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")

import app as app_module  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


class FakeStream:
    def __init__(self, chunks: list[str], stop_reason: str = "end_turn"):
        self.chunks, self.stop_reason = chunks, stop_reason

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    @property
    def text_stream(self):
        async def gen():
            for c in self.chunks:
                yield c
        return gen()

    async def get_final_message(self):
        usage = SimpleNamespace(input_tokens=100, output_tokens=20, cache_read_input_tokens=0)
        return SimpleNamespace(stop_reason=self.stop_reason, usage=usage)


class FakeClient:
    def __init__(self, stream: FakeStream):
        self.calls: list[dict] = []
        self._stream = stream
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._open))

    def _open(self, **kwargs):
        self.calls.append(kwargs)
        return self._stream


def events(resp) -> list[dict]:
    return [json.loads(line[6:]) for line in resp.text.splitlines() if line.startswith("data: ")]


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    app_module._hits.clear()


@pytest.fixture
def http():
    return TestClient(app_module.app)


def test_retrieval_english():
    hits = app_module.INDEX.search("Do you do multi-layer PCB fabrication?")
    assert hits and hits[0].title.startswith("PCB")


def test_retrieval_vietnamese():
    hits = app_module.INDEX.search("thiết kế mạch in nhiều lớp")
    assert any(h.title.startswith("Dịch vụ") for h in hits)


def test_health(http):
    body = http.get("/health").json()
    assert body["status"] == "ok" and body["chunks"] > 0


def test_chat_streams_text_and_sources(http, monkeypatch):
    fake = FakeClient(FakeStream(["Chúng tôi ", "thiết kế PCB [PCB Design and Fabrication]."]))
    monkeypatch.setattr(app_module, "client", fake)
    resp = http.post("/api/chat", json={"messages": [
        {"role": "assistant", "content": "Hi! How can I help?"},           # leading assistant turn is dropped
        {"role": "user", "content": "Bên bạn có làm PCB nhiều lớp không?"},
    ]})
    assert resp.status_code == 200
    ev = events(resp)
    assert "".join(e["text"] for e in ev if e["type"] == "text").startswith("Chúng tôi thiết kế PCB")
    assert ev[-1]["type"] == "done" and ev[-1]["sources"]

    call = fake.calls[0]
    assert call["model"] == app_module.MODEL
    assert call["messages"][0]["role"] == "user"                          # starts with a user turn
    assert "<documents>" in call["messages"][-1]["content"]               # retrieved context attached
    assert "PCB" in call["messages"][-1]["content"]
    assert call["system"][0]["text"] == app_module.SYSTEM_PROMPT
    assert call["fallbacks"] == "default"


def test_refusal_becomes_error_event(http, monkeypatch):
    monkeypatch.setattr(app_module, "client", FakeClient(FakeStream([], stop_reason="refusal")))
    ev = events(http.post("/api/chat", json={"messages": [{"role": "user", "content": "hello"}]}))
    assert ev[-1]["type"] == "error"


def test_rejects_assistant_last(http):
    resp = http.post("/api/chat", json={"messages": [{"role": "user", "content": "a"},
                                                     {"role": "assistant", "content": "b"}]})
    assert resp.status_code == 400


def test_rejects_too_long(http):
    resp = http.post("/api/chat", json={"messages": [{"role": "user", "content": "x" * 3000}]})
    assert resp.status_code == 413


def test_rate_limit(http, monkeypatch):
    monkeypatch.setattr(app_module, "client", FakeClient(FakeStream(["ok"])))
    monkeypatch.setattr(app_module, "RATE_LIMIT_PER_MIN", 2)
    codes = [http.post("/api/chat", json={"messages": [{"role": "user", "content": "hi"}]}).status_code
             for _ in range(3)]
    assert codes == [200, 200, 429]
