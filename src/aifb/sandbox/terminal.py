"""Launch a command inside a profile sandbox (env + proxy bridge + egress).

Fail-closed contract: if the profile has a proxy and the egress check does
not pass, the target command is NOT started. No silent direct fallback.
"""
from __future__ import annotations

import subprocess
from typing import List, Optional

from ..profiles import secrets
from ..profiles.model import Profile
from . import egress
from .env import build_env
from .proxy import ProxyBridge


class SandboxError(RuntimeError):
    pass


def prepare(profile: Profile, check: bool = True):
    """Start bridge (if proxy), verify egress, return (env, bridge)."""
    bridge: Optional[ProxyBridge] = None
    bridge_url = None
    if profile.proxy:
        if profile.proxy.type != "socks5":
            raise SandboxError("Sprint 1 bridge supports SOCKS5 upstreams only")
        bridge = ProxyBridge(
            profile.proxy.host, profile.proxy.port,
            username=secrets.get_secret(profile.proxy.username_ref),
            password=secrets.get_secret(profile.proxy.password_ref),
        ).start()
        bridge_url = bridge.url
    try:
        # fail_closed cannot be bypassed by check=False; check only adds
        # verification when fail_closed is off.
        if profile.proxy and (profile.proxy.fail_closed or check):
            result = egress.check_egress(bridge_url, profile.proxy.expected_country)
            if not result.ok:
                raise SandboxError(f"egress check failed, not launching: {result.error}")
        env = build_env(profile, proxy_bridge_url=bridge_url)
    except Exception:
        if bridge:
            bridge.stop()
        raise
    return env, bridge


def run_in_sandbox(profile: Profile, argv: List[str], check: bool = True) -> int:
    env, bridge = prepare(profile, check=check)
    try:
        return subprocess.run(argv, env=env).returncode
    finally:
        if bridge:
            bridge.stop()
