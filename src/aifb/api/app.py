"""Local API (127.0.0.1 only). Same surface the future Tauri shell will use:
React talks HTTP/WS to this service, never to Tauri commands for business logic.
Auth token + Host check are required before any non-loopback exposure.
"""
from __future__ import annotations

import os
import secrets as _secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from pathlib import Path

from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ..profiles.consistency import check_profile
from ..profiles.model import BrowserConfig, Profile, ProxyConfig
from ..profiles.store import ProfileStore
from ..profiles.templates import TEMPLATES, get_template
from .launcher import Launcher

app = FastAPI(title="aifb local API", version="0.0.1")
# DNS-rebinding guard: only loopback Host headers are served.
app.add_middleware(TrustedHostMiddleware,
                   allowed_hosts=["localhost", "127.0.0.1", "[::1]"])
_store = ProfileStore()
_launcher = Launcher()
_TOKEN = os.environ.get("AIFB_API_TOKEN") or _secrets.token_urlsafe(24)


def require_token(x_aifb_token: str = Header(default="")) -> None:
    if not _secrets.compare_digest(x_aifb_token, _TOKEN):
        raise HTTPException(status_code=401, detail="bad token")


@app.get("/health")
def health():
    return {"ok": True, "service": "aifb"}


@app.get("/profiles", dependencies=[Depends(require_token)])
def list_profiles():
    return [{**p.model_dump(), "running": _launcher.status(p.id)}
            for p in _store.list()]


@app.post("/profiles", dependencies=[Depends(require_token)])
def create_profile(profile: Profile):
    try:
        return _store.create(profile).model_dump()
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/profiles/{profile_id}", dependencies=[Depends(require_token)])
def get_profile(profile_id: str):
    p = _store.get(profile_id)
    if p is None:
        raise HTTPException(status_code=404, detail="not found")
    return p.model_dump()


@app.delete("/profiles/{profile_id}", dependencies=[Depends(require_token)])
def delete_profile(profile_id: str):
    if not _store.delete(profile_id):
        raise HTTPException(status_code=404, detail="not found")
    return {"deleted": profile_id}


@app.get("/", response_class=HTMLResponse)
def index():
    return (Path(__file__).parent / "static" / "index.html").read_text(
        encoding="utf-8")


@app.get("/templates", dependencies=[Depends(require_token)])
def list_templates():
    return [vars(t) for t in TEMPLATES.values()]


class FromTemplate(BaseModel):
    id: str
    template: str
    proxy: str | None = None


@app.post("/profiles/from-template", dependencies=[Depends(require_token)])
def create_from_template(body: FromTemplate):
    from urllib.parse import urlparse

    try:
        tpl = get_template(body.template)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    proxy_cfg = None
    if body.proxy:
        u = urlparse(body.proxy)
        if u.username or u.password:
            raise HTTPException(status_code=400,
                                detail="credentials in proxy URL are refused")
        if u.scheme != "socks5" or not u.hostname or not u.port:
            raise HTTPException(status_code=400,
                                detail="proxy must be socks5://host:port")
        proxy_cfg = ProxyConfig(host=u.hostname, port=u.port,
                                expected_country=tpl.country)
    profile = Profile(
        id=body.id, name=body.id, proxy=proxy_cfg,
        browser=BrowserConfig(os=tpl.os, locale=tpl.locale,
                              timezone=tpl.timezone, template=tpl.id))
    try:
        return _store.create(profile).model_dump()
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/profiles/{profile_id}/check", dependencies=[Depends(require_token)])
def check(profile_id: str):
    p = _store.get(profile_id)
    if p is None:
        raise HTTPException(status_code=404, detail="not found")
    return {"issues": [vars(i) for i in check_profile(p)]}


@app.post("/profiles/{profile_id}/launch", dependencies=[Depends(require_token)])
def launch(profile_id: str):
    p = _store.get(profile_id)
    if p is None:
        raise HTTPException(status_code=404, detail="not found")
    try:
        _launcher.launch(p)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"running": profile_id}


@app.post("/profiles/{profile_id}/close", dependencies=[Depends(require_token)])
def close(profile_id: str):
    return {"closed": _launcher.close(profile_id)}


# --- Agent runs (one at a time per profile, steps polled by the UI) ---
import threading as _threading

_agent_runs: dict = {}


class AgentTask(BaseModel):
    task: str
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    max_steps: int = 25


@app.post("/profiles/{profile_id}/agent", dependencies=[Depends(require_token)])
def start_agent(profile_id: str, body: AgentTask):
    p = _store.get(profile_id)
    if p is None:
        raise HTTPException(status_code=404, detail="not found")
    if _agent_runs.get(profile_id, {}).get("status") == "running":
        raise HTTPException(status_code=409, detail="agent already running")
    run = {"status": "running", "answer": "", "steps": []}
    _agent_runs[profile_id] = run

    def work():
        from ..agent.browser_agent import run_agent
        from ..agent.llm import LlmClient, LlmConfig
        try:
            llm = LlmClient(LlmConfig(base_url=body.base_url, model=body.model))
            result = run_agent(p, body.task, llm, max_steps=body.max_steps,
                               on_step=lambda a: run["steps"].append(a))
            run["status"], run["answer"] = result.status, result.answer
        except Exception as e:
            run["status"], run["answer"] = "error", str(e)

    _threading.Thread(target=work, daemon=True).start()
    return {"status": "running"}


@app.get("/profiles/{profile_id}/agent", dependencies=[Depends(require_token)])
def agent_status(profile_id: str):
    return _agent_runs.get(profile_id, {"status": "idle", "answer": "",
                                        "steps": []})
