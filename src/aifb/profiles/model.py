"""Identity profile data model.

One identity = browser environment + proxy + CLI sandbox (Claude Code / Codex).
Credentials are never stored here, only references into the OS keyring.
"""
from __future__ import annotations

import re
import secrets
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from .. import config

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


class ProxyConfig(BaseModel):
    type: Literal["socks5"] = "socks5"  # HTTP upstreams not supported yet
    host: str
    port: int = Field(ge=1, le=65535)
    username_ref: Optional[str] = None  # keyring reference, never the value
    password_ref: Optional[str] = None
    expected_country: Optional[str] = None  # ISO code, checked fail-closed
    fail_closed: bool = True


class BrowserConfig(BaseModel):
    engine: Literal["camoucat"] = "camoucat"
    os: Literal["windows", "macos", "linux"] = "linux"
    locale: Optional[str] = None
    timezone: Optional[str] = None
    geoip: bool = True  # align timezone/locale/WebRTC IP to proxy exit
    template: Optional[str] = None  # device template id (profiles.templates)
    # headed: real desktop window (best fingerprint).
    # virtual: Xvfb display; WebGL works but renders llvmpipe on GPU-less
    # hosts, which itself reads as a server. headless: native headless;
    # WebGL context is null on GPU-less hosts. Both server modes are
    # detectable trade-offs, chosen explicitly per profile.
    headless_mode: Literal["headed", "virtual", "headless"] = "headed"
    # Camoucat draws a fresh fingerprint on every launch; we persist the
    # generated fingerprint dict per profile and pass it back so the same
    # profile presents the same device. Stored as JSON next to the profile.
    fingerprint_file: str = "fingerprint.json"

    @field_validator("fingerprint_file")
    @classmethod
    def _check_fp_file(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.json", v) or ".." in v:
            raise ValueError("fingerprint_file must be a plain .json basename")
        return v


class CliConfig(BaseModel):
    git_name: Optional[str] = None
    git_email: Optional[str] = None
    shared_skills: bool = True


class Profile(BaseModel):
    schema_version: int = 1
    id: str
    name: str
    seed: str = Field(default_factory=lambda: secrets.token_hex(16))
    proxy: Optional[ProxyConfig] = None
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    cli: CliConfig = Field(default_factory=CliConfig)

    @field_validator("id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        if not _ID_RE.match(v):
            raise ValueError("id must be lowercase slug [a-z0-9_-], 2-64 chars")
        return v

    # --- derived paths (single source of truth for isolation layout) ---
    @property
    def root(self) -> Path:
        return config.profiles_root() / self.id

    @property
    def browser_dir(self) -> Path:
        return self.root / "browser"

    @property
    def claude_dir(self) -> Path:
        return self.root / "claude"

    @property
    def codex_dir(self) -> Path:
        return self.root / "codex"

    @property
    def anthropic_dir(self) -> Path:
        # Console (keyless) logins live outside CLAUDE_CONFIG_DIR; pin them too.
        return self.root / "anthropic"

    @property
    def home_dir(self) -> Path:
        return self.root / "home"

    @property
    def gitconfig_path(self) -> Path:
        return self.root / "gitconfig"

    @property
    def fingerprint_path(self) -> Path:
        return self.root / self.browser.fingerprint_file

    def ensure_dirs(self) -> None:
        for d in (self.root, self.browser_dir, self.claude_dir,
                  self.codex_dir, self.anthropic_dir, self.home_dir):
            d.mkdir(parents=True, exist_ok=True)
            try:
                d.chmod(0o700)
            except OSError:
                pass
