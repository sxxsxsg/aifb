<div align="center">

# aifb

### Open-source AI fingerprint browser

**One identity profile = one isolated browser + one proxy + one AI agent + one CLI sandbox.**

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Release](https://img.shields.io/badge/release-v0.0.2-22c55e.svg)](https://github.com/sxxsxsg/aifb/releases)
![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-64748b.svg)
![Camoucat](https://img.shields.io/badge/Camoucat-0.5.12-f97316.svg)

**English** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

[Features](#features) · [Comparison](#comparison) · [Architecture](#architecture) · [Download](#download) · [Quick start](#quick-start) · [MCP](#mcp) · [Limitations](#limitations)

</div>

![aifb identity profiles UI](docs/ui.png)

---

## What is aifb?

**aifb** is a local-first, open-source fingerprint browser that treats an identity as more than a browser profile.

A browser can keep cookies separate, but the terminal next to it may still use your default Git identity, inherited credentials, and a completely different network connection. An AI agent can introduce yet another execution environment.

With aifb, all three work within the same identity profile.

- **Browser** — a persistent device fingerprint, isolated cookies, and separate login state.
- **Network** — a bound proxy with fail-closed egress verification.
- **AI agent** — bring your own model, hand sensitive steps back to a human, and record repeatable workflows.
- **CLI sandbox** — separate configuration directories, Git identity, and the same network egress as the browser.

The underlying browser engine is [Camoucat](#browser-engine), formerly Camoufox. aifb adds the identity management, automation, and developer tooling around it.

> **One profile, one stable device.** Close the browser, come back tomorrow, and the profile retains its fingerprint instead of generating a new one on every launch.

## Features

### Persistent identity profiles

Each profile owns its browser fingerprint and browsing state. Different profiles keep their cookies and logins separate, while successive launches of the same profile retain its device identity.

Choose from **10 device templates** and use the built-in consistency self-check to inspect the relationship between locale, timezone, IP address, screen, and operating system.

| Component | Profile behavior |
| :--- | :--- |
| Device fingerprint | Generated for the profile and persisted across launches |
| Cookies and logins | Isolated between profiles |
| Device template | Select from 10 predefined templates |
| Consistency check | Covers locale, timezone, IP, screen, and OS |
| Proxy | Bound to the profile, with verified egress |
| CLI environment | Separate configuration and Git identity |

### Proxy binding that fails closed

A profile's network configuration is part of its identity. aifb verifies the configured egress rather than silently assuming that a proxy is working.

If verification fails, aifb fails closed instead of falling back to an unproxied connection. The browser and CLI sandbox use the same egress.

**Currently supported:** SOCKS5.

### AI agent with human takeover

Connect any **OpenAI-compatible endpoint** using your own API key. The agent operates in the selected browser profile, using its existing session and network configuration.

Sensitive interactions remain under human control. The agent hands over when a task reaches:

- Password entry
- CAPTCHA challenges
- Payment steps

You choose the model provider and retain control of the sensitive parts of the session.

### Record once, replay without a model

Save an agent task as a named workflow and replay it later. Workflows use labels to identify interactions rather than asking a model to decide every step again.

```bash
# Run an agent task and save the workflow
aifb agent jp-work "task" --save-as flow1

# Replay the saved workflow
aifb workflow replay jp-work flow1
```

**Replay has zero model cost.** The original agent run may incur charges from your model provider; replay does not require another model call.

### A CLI sandbox for each identity

Browser isolation alone does not separate the developer tools running alongside it. aifb provides a per-identity CLI environment for that purpose.

```bash
aifb sandbox run jp-work -- claude
```

| Environment | Isolation behavior |
| :--- | :--- |
| `CLAUDE_CONFIG_DIR` | Per-identity configuration directory |
| `CODEX_HOME` | Per-identity configuration directory |
| Git | Separate Git identity |
| Inherited credentials | Stripped from the parent environment |
| Network | Same egress as the profile's browser |

### Desktop, web, CLI, or MCP

Use the interface that fits your workflow. All four operate on the same profile model.

| Interface | Best for |
| :--- | :--- |
| **Desktop** | Managing identities and interactive browsing in a Tauri 2 application |
| **Web UI** | Local browser-based management, bound to `127.0.0.1` with token authentication |
| **CLI** | Running agents, replaying workflows, and launching sandboxed commands |
| **MCP** | Giving an MCP client access to profile, browser, agent, and workflow tools |

## Comparison

Camoucat is a browser engine. aifb is an identity management and automation layer built around that engine.

| Capability | aifb | Camoucat engine | Typical anti-detect browsers |
| :--- | :---: | :---: | :---: |
| Open source | ✅ Apache-2.0 | ✅ MPL-2.0 | Varies |
| Engine-level fingerprint spoofing | ✅ Via Camoucat | ✅ | Varies |
| Persistent per-profile fingerprint | ✅ | No, regenerated at launch | Common |
| Managed identity profiles | ✅ | — | Common |
| Cookie and login isolation | ✅ | Not managed | Common |
| Device templates | ✅ 10 | Not managed | Varies |
| Built-in consistency self-check | ✅ | — | Varies |
| Fail-closed proxy verification | ✅ | Not managed | Varies |
| Built-in BYOK AI agent | ✅ | — | Varies |
| Human takeover for sensitive steps | ✅ | — | Varies |
| Model-free workflow replay | ✅ | — | Varies |
| Per-identity CLI sandbox | ✅ | — | Varies |
| MCP server | ✅ 9 tools | — | Varies |
| Local-first, zero telemetry | ✅ | Telemetry disabled in aifb | Varies |

The last column describes a broad product category, not a benchmark of individual vendors. A dash means the capability is outside the engine's role.

## Architecture

```mermaid
flowchart TB
    Desktop[Desktop · Tauri 2]
    Web[Local Web UI]
    CLI[Command line]
    MCP[MCP · stdio]

    Desktop --> Core
    Web --> Core
    CLI --> Core
    MCP --> Core

    Core[aifb · Identity management]
    Core --> Profile

    subgraph Profile[Identity profile]
        Device[Persistent fingerprint]
        State[Cookies and login state]
        Browser[Isolated browser]
        Agent[AI agent]
        Workflow[Recorded workflows]
        Sandbox[CLI sandbox]
        Proxy[Bound SOCKS5 proxy]

        Device --> Browser
        State --> Browser
        Agent --> Browser
        Workflow --> Browser
        Browser --> Proxy
        Sandbox --> Proxy
    end

    Engine[Shared Camoucat 0.5.12 engine] --> Browser
    Agent -.-> Model[Your OpenAI-compatible endpoint]
    Proxy --> Check{Egress verified?}
    Check -->|Yes| Network[Network]
    Check -->|No| Stop[Stop · fail closed]
```

### Browser engine

Camoucat, formerly Camoufox, is an MPL-2.0 Firefox fork that implements fingerprint spoofing at the browser-engine level.

On its own, Camoucat redraws the fingerprint on each launch. It does not manage identities. aifb persists the fingerprint for each profile and manages the surrounding browser state, network configuration, and execution environments.

| Component | Details |
| :--- | :--- |
| Engine version | Camoucat `0.5.12` — pinned |
| Browser family | Firefox |
| Engine telemetry | Disabled |
| aifb application | Approximately 20 MB |
| First-run engine download | Approximately 1.3 GB, including fonts |
| Download integrity | Hash-verified |
| Engine storage | Shared across profiles |

The engine is downloaded once and shared. Creating another profile does not require another 1.3 GB engine download.

## Download

### v0.0.2

Get the latest packages from [GitHub Releases](https://github.com/sxxsxsg/aifb/releases).

| Platform | Package | Download |
| :--- | :--- | :---: |
| macOS · Apple Silicon | `.dmg` | [Download](https://github.com/sxxsxsg/aifb/releases) |
| Windows | `setup.exe` | [Download](https://github.com/sxxsxsg/aifb/releases) |
| Windows · Portable | `portable.zip` | [Download](https://github.com/sxxsxsg/aifb/releases) |
| Linux | `.AppImage` | [Download](https://github.com/sxxsxsg/aifb/releases) |
| Linux · Debian package | `.deb` | [Download](https://github.com/sxxsxsg/aifb/releases) |

> [!IMPORTANT]
> The v0.0.1 packages are **unsigned**. Your operating system may display a security warning. Download only from the official repository and verify the source before opening a package.

Allow approximately **1.3 GB** for the shared browser engine and fonts on first launch. The application download itself is approximately **20 MB**.

## Quick start

### 1. Install from source

For development, start in the repository root and create a Python virtual environment.

```bash
python3 -m venv .venv
```

Activate it on macOS or Linux:

```bash
source .venv/bin/activate
```

Or in Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the project and fetch the browser engine:

```bash
pip install -e ".[dev]"
camoucat fetch
```

### 2. Create your first profile

The following example uses the `win-office-jp` device template and a local SOCKS5 proxy.

```bash
aifb profile create jp-work --template win-office-jp --proxy socks5://127.0.0.1:1080
```

Replace the proxy address with your own working SOCKS5 endpoint. The example assumes a proxy is already listening on port `1080`.

### 3. Start the local Web UI

```bash
aifb serve
```

The Web UI binds to `127.0.0.1` and uses token authentication. Use it to manage your profiles and browser sessions locally.

### 4. Run an agent task

Configure your OpenAI-compatible endpoint and API key, then run a task inside the profile.

```bash
aifb agent jp-work "task" --save-as flow1
```

Replace `task` with your instruction. The `--save-as` option records a named workflow for later use.

### 5. Replay the workflow

```bash
aifb workflow replay jp-work flow1
```

### 6. Launch a CLI tool in the same identity

```bash
aifb sandbox run jp-work -- claude
```

The command runs with the profile's CLI configuration, Git identity, and network egress.

## MCP

The built-in Model Context Protocol server exposes **9 tools** over `stdio`. No separate HTTP transport is required.

### Connect with Claude Code

```bash
claude mcp add aifb -- aifb mcp
```

### Start the server directly

```bash
aifb mcp
```

For another MCP client, configure `aifb` as the executable and `mcp` as its argument.

### Available tools

| Tool | Purpose |
| :--- | :--- |
| `profile_list` | List identity profiles |
| `profile_create` | Create an identity profile |
| `profile_check` | Check profile consistency |
| `browser_launch` | Launch a profile's browser |
| `browser_close` | Close a profile's browser |
| `agent_run` | Run an AI agent task |
| `workflow_list` | List recorded workflows |
| `workflow_replay` | Replay a saved workflow |
| `sandbox_env` | Get the profile's sandbox environment |

## Design rules

| Rule | What it means |
| :--- | :--- |
| **Local first** | Identity management runs locally. The Web UI listens on loopback. |
| **Zero telemetry** | aifb does not collect usage telemetry. Engine telemetry is disabled. |
| **Secrets stay in the OS keyring** | Configuration stores credential references rather than raw secret values. |
| **Fail closed** | Failed proxy verification must not result in a direct connection. |
| **Stable identity** | A profile retains its device fingerprint across launches. |
| **Human control** | Passwords, CAPTCHAs, and payments are handed back to the user. |

Local-first does not mean offline. Browsing uses the network, the engine requires an initial download, and AI requests go to the model endpoint you configure.

## Verification results

The following results were observed during testing. They describe the tested configuration, not a guarantee for every machine, proxy, or website.

| Check | Observed result |
| :--- | :--- |
| CreepJS · Headless | 0% |
| CreepJS · Stealth | 0% |
| Pixelscan | Judged human |
| WebRTC | No leak observed |
| Residential proxy chain | Verified |

Browser diagnostics and third-party detection methods change over time. A successful check does not establish anonymity or guarantee acceptance by a website.

## Limitations

- **Desktop-first browsing.** A headed desktop browser is the primary environment. GPU-less headless environments may lack WebGL or use `llvmpipe` software rendering.
- **Firefox compatibility.** Camoucat is based on Firefox. Sites that require Chrome-specific behavior may not work as expected.
- **SOCKS5 only.** Other proxy protocols are not currently supported.
- **Unsigned packages.** The v0.0.1 desktop builds are not code-signed.
- **Model costs.** Agent execution depends on your chosen endpoint and its pricing. Only recorded workflow replay has zero model cost.
- **External changes.** Label-based workflows depend on the target interface. A website changing its labels or interaction flow can affect replay.

> aifb is designed for privacy, identity isolation, and legitimate multi-account management. It is not designed to bypass bans or override a service's access restrictions.

## License

**aifb** is released under the [Apache License 2.0](LICENSE).

**Camoucat** is a separate browser engine licensed under the [Mozilla Public License 2.0](https://www.mozilla.org/en-US/MPL/2.0/). Its original licensing terms continue to apply.

---

<div align="center">

**aifb** · One profile, one stable device.

[Download](https://github.com/sxxsxsg/aifb/releases) · [Quick start](#quick-start) · [Back to top](#aifb)

</div>
