---
name: verify-aifb
description: Drive aifb the way a user does and prove behavior with evidence — CLI profile lifecycle, local Web UI/API, browser launch with fail-closed egress, agent ask_human, CLI sandbox, MCP stdio. Use before claiming any aifb change works, before tagging a release, and when a user report needs reproducing.
---

# Verify aifb

aifb is an identity-profile browser: one profile binds a Camoucat browser,
an optional proxy, an AI agent, and a CLI sandbox. Surfaces, in order of
how users touch them: the Tauri desktop app (shell + PyInstaller sidecar),
the local Web UI/API (`aifb serve`), the CLI (`aifb ...`), and MCP stdio
(`aifb mcp`). A green unit suite has repeatedly shipped broken packages,
so proof means driving the real surface, not the test suite alone.

## Launch

Isolation is mandatory: always run verification against a throwaway
`AIFB_HOME`, never the user's real profile store.

```bash
cd <repo>
export AIFB_HOME="$(mktemp -d)/aifb-home"
.venv/bin/aifb templates            # CLI answers, templates listed
AIFB_API_TOKEN=verify-token .venv/bin/aifb serve --port 0   # prints URL with token fragment
```

Ready means: `GET /health` returns ok **and** `GET /profiles` with header
`X-AIFB-Token: verify-token` returns a list. A listening port alone is
not ready. Teardown: kill the serve process you started (by PID, never
by name), then remove the temp `AIFB_HOME`. Evidence (logs, screenshots,
JSON responses) goes to a directory outside `AIFB_HOME` and survives
teardown.

The browser engine (Camoucat, ~1.3 GB download, ~2.5 GB installed) lives
in the OS cache and is shared across profiles and versions. First launch
on a clean machine downloads it plus GeoIP/fingerprint data; a
verification run that skips first-download paths has not verified first
run. Note in the report whether caches were warm or cold.

## Doctor

One read-only pass before driving anything:

```bash
.venv/bin/aifb --help                       # CLI imports resolve
.venv/bin/python -c "import camoucat"       # engine package importable
curl -s localhost:<port>/health             # API up (when serve is running)
```

If `import camoucat` fails in a packaged sidecar, that is the v0.0.1
defect class: packaging missed lazily imported dependencies. Stop and
report; do not verify around it.

## Drive

Prefer the shipped helper, which runs the whole non-browser pass in an
isolated home and prints one PASS/FAIL line per check:

```bash
.agents/skills/verify-aifb/scripts/verify.sh            # CLI + API + MCP
.agents/skills/verify-aifb/scripts/verify.sh --browser  # + real browser launch
.agents/skills/verify-aifb/scripts/verify.sh --tests    # + pytest suite
```

Manual recipes per feature live in `features/`. Stable handles: CLI
subcommands, API routes with the token header, MCP JSON-RPC over stdio.
Never drive the user's real desktop app instance or real `AIFB_HOME`;
two verification instances may run side by side only with distinct
`AIFB_HOME` and distinct serve ports.

## Evidence

A proof captures the action and the resulting state, not just a final
screen: the command or request, its exit code/response body, and the
side effect (profile directory created/removed, browser process state,
egress IP reported). Standards:

- Exercise the real user path. Internal setters and test-only endpoints
  prove nothing about the shipped surface.
- Fail-closed claims need a negative proof: a profile whose proxy is
  dead or whose expected country mismatches must be **refused**, with
  the refusal message captured. A successful launch alone does not
  prove fail-closed.
- Packaged-artifact claims need the packaged artifact: install/extract
  the actual bundle, launch through the desktop shell with no console
  attached and empty caches, and complete the core action (create
  profile → Launch). CI green, artifact size, and "sidecar starts" are
  proxies, not proof.
- State what the environment cannot prove (real GPU WebGL, headed
  window behavior, residential-proxy WebRTC alignment, Windows
  no-console handles) as unverified, naming who/what can verify it.

## Cleanup

Kill only processes this run started, by PID. Remove the temp
`AIFB_HOME`. Keep evidence. After cleanup, confirm the evidence files
still exist — a cleanup that eats the proof fails the run. Run cleanup
after failed iterations too; broken attempts must not strand serve
processes, browsers, or ports.

## Helpers

- `scripts/verify.sh` — isolated end-to-end pass (see Drive). Exit code
  0 only when every check it ran passed; skipped browser checks are
  printed as SKIP, never silently counted as pass.
