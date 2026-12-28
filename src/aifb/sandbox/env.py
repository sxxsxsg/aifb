"""Build the isolated environment for a profile's CLI sandbox.

Rules (verified against Claude Code / Codex behaviour, 2026-12):
- Neither CLI reliably supports SOCKS5; both get a local HTTP proxy bridge.
- Claude Code reads lowercase proxy vars first, Codex prefers uppercase:
  write both cases with the same value, and drop inherited ALL_PROXY.
- Inherited credential env vars outrank logins and would cross accounts:
  strip them unless the profile explicitly provides its own.
- $CODEX_HOME/.env overrides injected vars; the launcher owns that file.
"""
from __future__ import annotations

import os
from typing import Dict, Mapping, Optional

from ..profiles.model import Profile

# Inherited vars that would leak another account / gateway into the sandbox.
STRIP_VARS = {
    "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL",
    "ANTHROPIC_PROFILE", "CLAUDE_CODE_OAUTH_TOKEN",
    "OPENAI_API_KEY", "OPENAI_BASE_URL",
    "CODEX_API_KEY", "CODEX_ACCESS_TOKEN",
    "ALL_PROXY", "all_proxy", "EMAIL",
    "AIFB_API_TOKEN", "SSH_AUTH_SOCK", "SSH_AGENT_PID",
    "GITHUB_TOKEN", "GH_TOKEN", "NETRC", "GIT_ASKPASS", "SSH_ASKPASS",
    "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_DATE",
    "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_DATE",
    "GIT_CONFIG", "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM", "GIT_DIR", "GIT_WORK_TREE",
}
_STRIP_PREFIXES = ("AWS_", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")
_MANAGED_KEYS = STRIP_VARS | {
    "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy",
    "NO_PROXY", "no_proxy", "CLAUDE_CONFIG_DIR", "ANTHROPIC_CONFIG_DIR",
    "CODEX_HOME", "CODEX_SQLITE_HOME", "HOME",
}


def build_env(
    profile: Profile,
    proxy_bridge_url: Optional[str] = None,
    base: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    profile.ensure_dirs()
    env = {k: v for k, v in (base if base is not None else os.environ).items()
           if k not in STRIP_VARS and not k.startswith(_STRIP_PREFIXES)}
    env["HOME"] = str(profile.home_dir)
    # Windows equivalents: tools that ignore HOME must not fall back to
    # the real user profile and leak identity across profiles.
    env["USERPROFILE"] = str(profile.home_dir)
    env["APPDATA"] = str(profile.home_dir / "AppData" / "Roaming")
    env["LOCALAPPDATA"] = str(profile.home_dir / "AppData" / "Local")
    env["XDG_CONFIG_HOME"] = str(profile.home_dir / ".config")
    env["XDG_CACHE_HOME"] = str(profile.home_dir / ".cache")
    env["XDG_DATA_HOME"] = str(profile.home_dir / ".local" / "share")
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"

    env["CLAUDE_CONFIG_DIR"] = str(profile.claude_dir)
    env["ANTHROPIC_CONFIG_DIR"] = str(profile.anthropic_dir)
    env["CODEX_HOME"] = str(profile.codex_dir)
    env["CODEX_SQLITE_HOME"] = str(profile.codex_dir)
    env["AIFB_PROFILE"] = profile.id

    if proxy_bridge_url:
        for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
            env[key] = proxy_bridge_url
        env["NO_PROXY"] = env["no_proxy"] = "localhost,127.0.0.1,::1"
    else:
        for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy",
                    "NO_PROXY", "no_proxy"):
            env.pop(key, None)

    if profile.browser.timezone:
        env["TZ"] = profile.browser.timezone
    if profile.browser.locale:
        env["LANG"] = profile.browser.locale.replace("-", "_") + ".UTF-8"
        env["LC_ALL"] = env["LANG"]

    if profile.cli.git_name:
        env["GIT_AUTHOR_NAME"] = env["GIT_COMMITTER_NAME"] = profile.cli.git_name
    if profile.cli.git_email:
        env["GIT_AUTHOR_EMAIL"] = env["GIT_COMMITTER_EMAIL"] = profile.cli.git_email
    env["GIT_CONFIG_GLOBAL"] = str(profile.gitconfig_path)
    _ensure_gitconfig(profile)
    _neutralize_codex_env(profile)
    return env


def _ensure_gitconfig(profile: Profile) -> None:
    if not profile.gitconfig_path.exists():
        lines = ["[user]"]
        if profile.cli.git_name:
            lines.append(f"\tname = {profile.cli.git_name}")
        if profile.cli.git_email:
            lines.append(f"\temail = {profile.cli.git_email}")
        profile.gitconfig_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _neutralize_codex_env(profile: Profile) -> None:
    """Codex loads $CODEX_HOME/.env over injected vars; keep it empty of
    proxy/credential keys so the launcher stays authoritative."""
    path = profile.codex_dir / ".env"
    if path.exists():
        import re
        kept = []
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
            if m and (m.group(1) in _MANAGED_KEYS
                      or m.group(1).startswith(_STRIP_PREFIXES)):
                continue
            kept.append(line)
        path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
