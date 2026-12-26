import os

os.environ["AIFB_API_TOKEN"] = "test-token"

from fastapi.testclient import TestClient

from aifb.api.app import app

client = TestClient(app, base_url="http://127.0.0.1")
H = {"x-aifb-token": "test-token"}


def test_ui_and_auth():
    assert client.get("/").status_code == 200
    assert client.get("/profiles").status_code == 401
    assert client.get("/templates", headers=H).status_code == 200
    # DNS-rebinding guard: foreign Host is refused
    bad = TestClient(app, base_url="http://evil.example")
    assert bad.get("/health").status_code == 400


def test_create_from_template_check_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    r = client.post("/profiles/from-template", headers=H,
                    json={"id": "ui-test", "template": "win-office-jp"})
    assert r.status_code == 200, r.text
    assert r.json()["browser"]["timezone"] == "Asia/Tokyo"
    r = client.get("/profiles/ui-test/check", headers=H)
    assert r.status_code == 200
    r = client.delete("/profiles/ui-test", headers=H)
    assert r.status_code == 200


def test_agent_endpoints_idle_and_404():
    r = client.get("/profiles/ui-test/agent", headers=H)
    assert r.status_code == 200 and r.json()["status"] == "idle"
    r = client.post("/profiles/nope/agent", headers=H, json={"task": "x"})
    assert r.status_code == 404
