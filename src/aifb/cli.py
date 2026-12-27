"""aifb CLI: profile management, browser smoke, CLI sandbox."""
from __future__ import annotations

import json
import sys
from typing import List, Optional

import typer

from .profiles.model import BrowserConfig, CliConfig, Profile, ProxyConfig
from .profiles.store import ProfileStore

app = typer.Typer(help="Open-source AI fingerprint browser (identity profiles)")
profile_app = typer.Typer(help="Manage identity profiles")
sandbox_app = typer.Typer(help="CLI sandbox (Claude Code / Codex isolation)")
app.add_typer(profile_app, name="profile")
app.add_typer(sandbox_app, name="sandbox")


def _store() -> ProfileStore:
    return ProfileStore()


@profile_app.command("create")
def profile_create(
    profile_id: str,
    name: Optional[str] = None,
    os_name: str = typer.Option("linux", "--os"),
    locale: Optional[str] = None,
    timezone: Optional[str] = None,
    proxy: Optional[str] = typer.Option(None, help="socks5://host:port"),
    expected_country: Optional[str] = None,
    git_name: Optional[str] = None,
    git_email: Optional[str] = None,
    template: Optional[str] = typer.Option(None, help="device template id"),
):
    if template:
        from .profiles.templates import get_template
        tpl = get_template(template)
        os_name = os_name if os_name != "linux" else tpl.os
        locale = locale or tpl.locale
        timezone = timezone or tpl.timezone
        expected_country = expected_country or tpl.country
    proxy_cfg = None
    if proxy:
        from urllib.parse import urlparse

        u = urlparse(proxy)
        if u.username or u.password:
            raise typer.BadParameter(
                "credentials in proxy URL are refused (argv/history leak); "
                "store them in the OS keyring and reference them")
        if u.scheme != "socks5" or not u.hostname or not u.port:
            raise typer.BadParameter("proxy must be socks5://host:port")
        proxy_cfg = ProxyConfig(type=u.scheme, host=u.hostname, port=u.port,
                                expected_country=expected_country)
    p = Profile(
        id=profile_id, name=name or profile_id, proxy=proxy_cfg,
        browser=BrowserConfig(os=os_name, locale=locale, timezone=timezone,
                              template=template),
        cli=CliConfig(git_name=git_name, git_email=git_email),
    )
    _store().create(p)
    typer.echo(json.dumps(p.model_dump(), ensure_ascii=False, indent=2))


@profile_app.command("list")
def profile_list():
    for p in _store().list():
        typer.echo(f"{p.id}\t{p.name}\tproxy={bool(p.proxy)}")


@profile_app.command("show")
def profile_show(profile_id: str):
    p = _store().get(profile_id)
    if p is None:
        typer.echo("not found", err=True)
        raise typer.Exit(1)
    typer.echo(json.dumps(p.model_dump(), ensure_ascii=False, indent=2))


@profile_app.command("delete")
def profile_delete(profile_id: str):
    if not _store().delete(profile_id):
        typer.echo("not found", err=True)
        raise typer.Exit(1)
    typer.echo(f"deleted {profile_id} (profile files and keyring refs removed)")


@app.command("browser-smoke")
def browser_smoke(profile_id: str, url: str = "about:blank",
                  native_headless: bool = typer.Option(
                      False, "--native-headless",
                      help="force native headless (WebGL will be null on GPU-less hosts)")):
    """Launch the profile browser in its configured mode, print identity."""
    from .browser.camoucat_adapter import collect_fingerprint, first_page, launch_context

    p = _store().get(profile_id)
    if p is None:
        typer.echo("not found", err=True)
        raise typer.Exit(1)
    with launch_context(p, headless=native_headless) as context:
        page = first_page(context)
        if url != "about:blank":
            page.goto(url)
        typer.echo(json.dumps(collect_fingerprint(page), ensure_ascii=False, indent=2))


@app.command("templates")
def list_templates():
    """List curated device templates."""
    from .profiles.templates import TEMPLATES
    for t in TEMPLATES.values():
        typer.echo(f"{t.id}\t{t.label}\t{t.locale} {t.timezone}")


@profile_app.command("check")
def profile_check(profile_id: str,
                  live: bool = typer.Option(False, "--live",
                                             help="launch browser and compare page-visible identity")):
    """Consistency self-check (static, or --live against the real page)."""
    from .profiles.consistency import check_profile

    p = _store().get(profile_id)
    if p is None:
        typer.echo("not found", err=True)
        raise typer.Exit(1)
    observed = None
    if live:
        from .browser.camoucat_adapter import collect_fingerprint, first_page, launch_context
        with launch_context(p) as context:
            page = first_page(context)
            observed = collect_fingerprint(page)
    issues = check_profile(p, observed)
    if not issues:
        typer.echo("OK: no consistency issues")
        return
    for issue in issues:
        typer.echo(f"[{issue.level}] {issue.message}")
    if any(i.level == "error" for i in issues):
        raise typer.Exit(2)


@sandbox_app.command("inspect")
def sandbox_inspect(profile_id: str):
    """Show the env a CLI would get, without launching anything."""
    from .sandbox.env import build_env

    p = _store().get(profile_id)
    if p is None:
        typer.echo("not found", err=True)
        raise typer.Exit(1)
    env = build_env(p, proxy_bridge_url="http://127.0.0.1:<bridge>" if p.proxy else None)
    keys = ["AIFB_PROFILE", "CLAUDE_CONFIG_DIR", "ANTHROPIC_CONFIG_DIR",
            "CODEX_HOME", "HTTPS_PROXY", "https_proxy", "NO_PROXY", "TZ", "LANG",
            "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_CONFIG_GLOBAL"]
    for k in keys:
        if k in env:
            typer.echo(f"{k}={env[k]}")


@sandbox_app.command("run", context_settings={"allow_extra_args": True,
                                             "ignore_unknown_options": True})
def sandbox_run(ctx: typer.Context, profile_id: str,
                no_check: bool = typer.Option(False, "--no-check",
                                              help="skip egress probe (not recommended)")):
    """Run a command in the profile sandbox: aifb sandbox run <id> -- claude"""
    from .sandbox.terminal import SandboxError, run_in_sandbox

    argv: List[str] = ctx.args[1:] if ctx.args[:1] == ["--"] else ctx.args
    if not argv:
        typer.echo("usage: aifb sandbox run <profile> -- <command...>", err=True)
        raise typer.Exit(2)
    p = _store().get(profile_id)
    if p is None:
        typer.echo("not found", err=True)
        raise typer.Exit(1)
    try:
        raise typer.Exit(run_in_sandbox(p, argv, check=not no_check))
    except SandboxError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)




@app.command("serve")
def serve(port: int = typer.Option(0, help="0 = random free port")):
    """Serve the local Web UI + API on 127.0.0.1 (token in URL fragment)."""
    import os
    import secrets as _secrets
    import socket

    import uvicorn

    sock = socket.socket()
    sock.bind(("127.0.0.1", port))
    sock.listen(128)
    port = sock.getsockname()[1]
    token = os.environ.get("AIFB_API_TOKEN") or _secrets.token_urlsafe(24)
    os.environ["AIFB_API_TOKEN"] = token
    typer.echo(f"aifb UI: http://127.0.0.1:{port}/#{token}")
    # Banner only after the socket is listening: the desktop shell
    # navigates as soon as it reads this line.
    config = uvicorn.Config("aifb.api.app:app", host="127.0.0.1",
                            port=port, log_level="warning")
    uvicorn.Server(config).run(sockets=[sock])


@app.command("agent")
def agent_run(profile_id: str, task: str,
              model: str = typer.Option("gpt-4o-mini", "--model"),
              base_url: str = typer.Option("https://api.openai.com/v1",
                                           "--base-url"),
              max_steps: int = typer.Option(25, "--max-steps"),
              save_as: Optional[str] = typer.Option(None, "--save-as")):
    """Run a natural-language task in the profile browser (BYOK)."""
    from .agent.browser_agent import run_agent
    from .agent.llm import LlmClient, LlmConfig

    p = _store().get(profile_id)
    if p is None:
        typer.echo("not found", err=True)
        raise typer.Exit(1)
    llm = LlmClient(LlmConfig(base_url=base_url, model=model))
    result = run_agent(p, task, llm, max_steps=max_steps,
                       on_step=lambda a: typer.echo(f"  {a}", err=True))
    if save_as and result.status == "done":
        from .agent.workflows import save_workflow
        save_workflow(save_as, task, result.steps)
        typer.echo(f"saved workflow {save_as}", err=True)
    typer.echo(json.dumps({"status": result.status, "answer": result.answer,
                           "steps": len(result.steps)},
                          ensure_ascii=False, indent=2))
    if result.status == "error":
        raise typer.Exit(2)


workflow_app = typer.Typer(help="Recorded agent workflows")
app.add_typer(workflow_app, name="workflow")


@workflow_app.command("list")
def workflow_list():
    from .agent.workflows import list_workflows
    for wf in list_workflows():
        typer.echo(f"{wf.name}\t{len(wf.steps)} steps\t{wf.task}")


@workflow_app.command("replay")
def workflow_replay(profile_id: str, name: str):
    from .agent.workflows import get_workflow, replay
    p = _store().get(profile_id)
    wf = get_workflow(name)
    if p is None or wf is None:
        typer.echo("profile or workflow not found", err=True)
        raise typer.Exit(1)
    result = replay(p, wf)
    typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] == "error":
        raise typer.Exit(2)


@app.command("mcp")
def mcp_serve():
    """Serve MCP over stdio for Claude Code / Codex / other agents."""
    from .mcp_server import serve_stdio
    serve_stdio()


if __name__ == "__main__":
    app()
