import json

import pytest

from aifb.browser.camoucat_adapter import ensure_fingerprint
from aifb.profiles.model import BrowserConfig, Profile, ProxyConfig
from aifb.profiles.store import ProfileStore
from aifb.sandbox import egress
from aifb.sandbox.env import build_env


def test_egress_missing_fields_fail_closed(monkeypatch):
    class FakeResp:
        status = 200
        def read(self): return b"{}"
    class FakeConn:
        def __init__(self, *a, **k): pass
        def set_tunnel(self, *a): pass
        def request(self, *a, **k): pass
        def getresponse(self): return FakeResp()
        def close(self): pass
    monkeypatch.setattr(egress.http.client, "HTTPSConnection", FakeConn)
    monkeypatch.setenv("NO_PROXY", "*")
    r = egress.check_egress("http://127.0.0.1:9999", expected_country="SG")
    assert not r.ok
    assert not egress.check_egress("http://example.com:9999").ok
    assert not egress.check_egress("http://127.0.0.1:9999",
                                   probe_url="ftp://x/").ok


def test_delete_then_recreate_does_not_inherit(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    store = ProfileStore()
    p = store.create(Profile(id="reuse-me", name="A"))
    (p.browser_dir / "cookies.txt").write_text("old-login")
    assert store.delete("reuse-me")
    assert not p.root.exists()
    p2 = store.create(Profile(id="reuse-me", name="B"))
    assert not (p2.browser_dir / "cookies.txt").exists()


def test_create_refuses_leftover_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    p = Profile(id="leftover", name="A")
    p.browser_dir.mkdir(parents=True)
    (p.browser_dir / "x").write_text("old")
    with pytest.raises(ValueError):
        ProfileStore().create(p)


def test_fingerprint_traversal_rejected():
    with pytest.raises(Exception):
        BrowserConfig(fingerprint_file="../other/fingerprint.json")
    with pytest.raises(Exception):
        BrowserConfig(fingerprint_file="/tmp/fingerprint.json")


def test_corrupt_fingerprint_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    p = Profile(id="corrupt-fp", name="A")
    p.ensure_dirs()
    p.fingerprint_path.write_text("{not json")
    with pytest.raises(RuntimeError):
        ensure_fingerprint(p)


def test_env_strips_cloud_and_agent_leaks(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    p = Profile(id="env-test", name="A")
    base = {"HOME": "/home/real", "SSH_AUTH_SOCK": "/tmp/agent",
            "AWS_SECRET_ACCESS_KEY": "x", "GITHUB_TOKEN": "x",
            "AIFB_API_TOKEN": "x", "PATH": "/bin"}
    env = build_env(p, base=base)
    assert env["HOME"].endswith("env-test/home")
    for k in ("SSH_AUTH_SOCK", "AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN",
              "AIFB_API_TOKEN"):
        assert k not in env


def test_codex_env_export_form_neutralized(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    p = Profile(id="codex-env", name="A")
    p.ensure_dirs()
    (p.codex_dir / ".env").write_text(
        'export NO_PROXY="*"\n HTTPS_PROXY = http://evil:1\nKEEP=1\n')
    build_env(p, proxy_bridge_url="http://127.0.0.1:9999", base={"PATH": "/bin"})
    text = (p.codex_dir / ".env").read_text()
    assert "NO_PROXY" not in text and "evil" not in text and "KEEP=1" in text
