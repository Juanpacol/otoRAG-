from fastapi.testclient import TestClient

from otorag.api import main
from otorag.agent.agent import Trace
from otorag.types import Answer, Chunk


class FakeAgent:
    def ask(self, q):
        c = Chunk("1", "texto", "Doc", 3, "v0", "es")
        return Answer("resp", [c], True), Trace([{"attempt": 1}])


def test_health_and_ask(monkeypatch):
    monkeypatch.setattr(main, "get_agent", lambda *a, **k: FakeAgent())
    c = TestClient(main.app)
    assert c.get("/health").json() == {"status": "ok"}
    r = c.post("/ask", json={"question": "¿Qué es el VPPB?"}).json()
    assert r["grounded"] and r["citations"][0]["page"] == 3
    assert c.post("/ask", json={"question": "a"}).status_code == 422


def test_red_flag_alert(monkeypatch):
    monkeypatch.setattr(main, "get_agent", lambda *a, **k: FakeAgent())
    c = TestClient(main.app)
    assert c.post("/ask", json={"question": "Tengo vértigo y pérdida súbita de audición"}).json()["alert"]
    assert c.post("/ask", json={"question": "¿Qué es el VPPB?"}).json()["alert"] is None
