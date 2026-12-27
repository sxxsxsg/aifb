"""MCP server (stdio, JSON-RPC) exposing aifb to Claude Code / Codex / etc.

Hand-rolled minimal MCP: initialize, tools/list, tools/call, ping.
Tools operate on the same profile store as the CLI/UI; browser launches
keep fail-closed egress verification. No network listener is opened.
"""
from __future__ import annotations

import json
import sys
from typing import Any, Callable, Dict

from .api.launcher import Launcher
from .profiles.consistency import check_profile
from .profiles.model import BrowserConfig, Profile, ProxyConfig
from .profiles.store import ProfileStore
from .profiles.templates import TEMPLATES, get_template

PROTOCOL_VERSION = "2024-11-05"
_launcher = Launcher()


def _store() -> ProfileStore:
    return ProfileStore()


def _profile_list(_args: dict) -> Any:
    return [{**p.model_dump(), "running": _launcher.status(p.id)}
            for p in _store().list()]


def _profile_create(args: dict) -> Any:
    tpl = get_template(args.get("template"))
    proxy_cfg = None
    if args.get("proxy"):
        from urllib.parse import urlparse
        u = urlparse(args["proxy"])
        if u.username or u.password:
            raise ValueError("credentials in proxy URL are refused")
        if u.scheme != "socks5" or not u.hostname or not u.port:
            raise ValueError("proxy must be socks5://host:port")
        proxy_cfg = ProxyConfig(
            host=u.hostname, port=u.port,
            expected_country=args.get("expected_country")
            or (tpl.country if tpl else None))
    browser = BrowserConfig(
        os=args.get("os") or (tpl.os if tpl else "linux"),
        locale=args.get("locale") or (tpl.locale if tpl else None),
        timezone=args.get("timezone") or (tpl.timezone if tpl else None),
        template=args.get("template"),
        headless_mode=args.get("headless_mode", "headed"))
    profile = Profile(id=args["id"], name=args.get("name") or args["id"],
                      proxy=proxy_cfg, browser=browser)
    return _store().create(profile).model_dump()


def _profile_check(args: dict) -> Any:
    p = _store().get(args["id"])
    if p is None:
        raise ValueError("profile not found")
    return {"issues": [vars(i) for i in check_profile(p)]}


def _browser_launch(args: dict) -> Any:
    p = _store().get(args["id"])
    if p is None:
        raise ValueError("profile not found")
    _launcher.launch(p, url=args.get("url", "about:blank"))
    return {"running": p.id}


def _browser_close(args: dict) -> Any:
    return {"closed": _launcher.close(args["id"])}


def _agent_run(args: dict) -> Any:
    from .agent.browser_agent import run_agent
    from .agent.llm import LlmClient, LlmConfig
    p = _store().get(args["id"])
    if p is None:
        raise ValueError("profile not found")
    llm = LlmClient(LlmConfig(
        base_url=args.get("base_url", "https://api.openai.com/v1"),
        model=args.get("model", "gpt-4o-mini")))
    result = run_agent(p, args["task"], llm,
                       max_steps=int(args.get("max_steps", 25)))
    if args.get("save_as") and result.status == "done":
        from .agent.workflows import save_workflow
        save_workflow(args["save_as"], args["task"], result.steps)
    return {"status": result.status, "answer": result.answer,
            "steps": result.steps}


def _workflow_list(_args: dict) -> Any:
    from .agent.workflows import list_workflows
    return [{"name": w.name, "task": w.task, "steps": len(w.steps)}
            for w in list_workflows()]


def _workflow_replay(args: dict) -> Any:
    from .agent.workflows import get_workflow, replay
    p, wf = _store().get(args["id"]), get_workflow(args["name"])
    if p is None or wf is None:
        raise ValueError("profile or workflow not found")
    return replay(p, wf)


def _sandbox_env(args: dict) -> Any:
    from .sandbox.env import build_env
    p = _store().get(args["id"])
    if p is None:
        raise ValueError("profile not found")
    env = build_env(p, proxy_bridge_url="http://127.0.0.1:<bridge>"
                    if p.proxy else None)
    keys = ["AIFB_PROFILE", "CLAUDE_CONFIG_DIR", "ANTHROPIC_CONFIG_DIR",
            "CODEX_HOME", "HOME", "HTTPS_PROXY", "NO_PROXY", "TZ", "LANG"]
    return {k: env.get(k) for k in keys}


TOOLS: Dict[str, Dict[str, Any]] = {
    "profile_list": {"fn": _profile_list, "description":
                     "List identity profiles with running state",
                     "schema": {"type": "object", "properties": {}}},
    "profile_create": {"fn": _profile_create, "description":
                       "Create a profile, optionally from a device template "
                       f"({', '.join(sorted(TEMPLATES))}) and a socks5 proxy",
                       "schema": {"type": "object", "required": ["id"],
                                  "properties": {
                                      "id": {"type": "string"},
                                      "template": {"type": "string"},
                                      "proxy": {"type": "string"},
                                      "expected_country": {"type": "string"},
                                      "headless_mode": {"type": "string"}}}},
    "profile_check": {"fn": _profile_check, "description":
                      "Consistency self-check for a profile",
                      "schema": {"type": "object", "required": ["id"],
                                 "properties": {"id": {"type": "string"}}}},
    "browser_launch": {"fn": _browser_launch, "description":
                       "Launch the profile browser (fail-closed egress check)",
                       "schema": {"type": "object", "required": ["id"],
                                  "properties": {"id": {"type": "string"},
                                                 "url": {"type": "string"}}}},
    "browser_close": {"fn": _browser_close, "description":
                      "Close a running profile browser",
                      "schema": {"type": "object", "required": ["id"],
                                 "properties": {"id": {"type": "string"}}}},
    "agent_run": {"fn": _agent_run, "description":
                  "Run a natural-language task in the profile browser (BYOK); "
                  "pauses for humans on password/captcha/payment",
                  "schema": {"type": "object", "required": ["id", "task"],
                             "properties": {"id": {"type": "string"},
                                            "task": {"type": "string"},
                                            "model": {"type": "string"},
                                            "base_url": {"type": "string"},
                                            "save_as": {"type": "string"}}}},
    "workflow_list": {"fn": _workflow_list, "description":
                      "List recorded workflows",
                      "schema": {"type": "object", "properties": {}}},
    "workflow_replay": {"fn": _workflow_replay, "description":
                        "Replay a recorded workflow in a profile",
                        "schema": {"type": "object",
                                   "required": ["id", "name"],
                                   "properties": {"id": {"type": "string"},
                                                  "name": {"type": "string"}}}},
    "sandbox_env": {"fn": _sandbox_env, "description":
                    "Show the isolated CLI sandbox env for a profile "
                    "(CLAUDE_CONFIG_DIR, CODEX_HOME, proxy, HOME)",
                    "schema": {"type": "object", "required": ["id"],
                               "properties": {"id": {"type": "string"}}}},
}


def handle(request) -> dict | None:
    if not isinstance(request, dict):
        return {"jsonrpc": "2.0", "id": None,
                "error": {"code": -32600, "message": "invalid request"}}
    method, req_id = request.get("method"), request.get("id")
    if req_id is None:  # notification
        return None
    try:
        if method == "initialize":
            result = {"protocolVersion": PROTOCOL_VERSION,
                      "capabilities": {"tools": {}},
                      "serverInfo": {"name": "aifb", "version": "0.0.4"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": [
                {"name": name, "description": t["description"],
                 "inputSchema": t["schema"]}
                for name, t in TOOLS.items()]}
        elif method == "tools/call":
            params = request.get("params") or {}
            tool = TOOLS.get(params.get("name"))
            if tool is None:
                raise ValueError(f"unknown tool {params.get('name')}")
            output = tool["fn"](params.get("arguments") or {})
            result = {"content": [{"type": "text",
                                   "text": json.dumps(output,
                                                      ensure_ascii=False)}],
                      "isError": False}
        else:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32601,
                              "message": f"method not found: {method}"}}
    except Exception as e:
        result = {"content": [{"type": "text", "text": str(e)}],
                  "isError": True}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def serve_stdio() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            continue
        response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
