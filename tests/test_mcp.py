import json

from aifb.mcp_server import handle


def call(name, args=None):
    r = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": name, "arguments": args or {}}})
    return json.loads(r["result"]["content"][0]["text"]), r["result"]["isError"]


def test_initialize_and_list():
    r = handle({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}})
    assert r["result"]["serverInfo"]["name"] == "aifb"
    r = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = [t["name"] for t in r["result"]["tools"]]
    assert "profile_list" in names and "agent_run" in names


def test_profile_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    out, err = call("profile_create",
                    {"id": "mcp-test", "template": "macbook-jp"})
    assert not err and out["browser"]["timezone"] == "Asia/Tokyo"
    out, err = call("profile_check", {"id": "mcp-test"})
    assert not err
    out, err = call("sandbox_env", {"id": "mcp-test"})
    assert out["CODEX_HOME"].endswith("mcp-test/codex")
    out, err = call("profile_list")
    assert [p["id"] for p in out] == ["mcp-test"]


def test_unknown_tool_is_error():
    r = handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                "params": {"name": "nope", "arguments": {}}})
    assert r["result"]["isError"]
