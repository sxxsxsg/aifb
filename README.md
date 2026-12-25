# aifb — Open-Source AI Fingerprint Browser

One **identity profile** = isolated browser + proxy + CLI sandbox
(Claude Code / Codex), fully open source, local-first. An AI agent layer
(bring your own model key) is planned on top of the same profile.

Existing anti-detect browsers only manage the browser. aifb also manages the
CLI environment: each identity gets its own `CLAUDE_CONFIG_DIR`, `CODEX_HOME`,
proxy egress (fail-closed verified), and Git identity, so browser and terminal
present the same identity when a proxy is configured.

## Status

Sprint 1 (core): profile store, CLI sandbox, proxy bridge, local API,
Camoucat browser adapter. Desktop shell (Tauri 2 + React) and the AI agent
layer come after the core interfaces stabilize. See `PLAN.md`.

## Quick start (dev)

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/camoucat fetch        # downloads the browser engine (~1.3 GB)
.venv/bin/aifb profile create jp-work --os linux --locale ja-JP \
    --timezone Asia/Tokyo --proxy socks5://127.0.0.1:1080 --expected-country JP
.venv/bin/aifb sandbox inspect jp-work
.venv/bin/aifb sandbox run jp-work -- claude
.venv/bin/aifb browser-smoke jp-work
.venv/bin/pytest -q
```

## Design rules

- Engine: [Camoucat](https://github.com/daijro/camoucat) (formerly Camoufox),
  MPL-2.0 Firefox fork with kernel-level fingerprint spoofing. Version pinned;
  telemetry always disabled.
- Fingerprint identity is persisted per profile (the engine re-draws it on
  every launch; we save and replay it so one profile = one stable device).
- Credentials live in the OS keyring; profiles store references only.
- Fail-closed: if a profile's proxy egress cannot be verified, its CLI and
  browser do not launch. No silent direct-connection fallback. SOCKS5
  upstreams only for now; HTTP upstreams are not supported yet.
- Local API requires a token and only serves loopback Host headers
  (DNS-rebinding guard); bind it to 127.0.0.1.
- Headless trade-off: on GPU-less hosts native headless has no WebGL and
  virtual-display mode renders llvmpipe. The intended deployment is the
  user's own desktop (headed mode, real GPU).

## Licence

Apache-2.0 for this codebase. The Camoucat browser is MPL-2.0 and its
launcher MIT; see upstream for details.

## MCP

`aifb mcp` serves MCP over stdio (profile_list/create/check,
browser_launch/close, agent_run, workflow_list/replay, sandbox_env).
Claude Code: `claude mcp add aifb -- aifb mcp`. Codex: add an
`[mcp_servers.aifb]` entry with `command = "aifb"`, `args = ["mcp"]`.
