"""All Camoucat API surface is isolated here (engine was renamed from
Camoufox in 2026-12; pin the version, expect churn).

Verified facts baked in:
- telemetry defaults ON upstream -> always pass telemetry=False.
- fingerprint identity is re-drawn every launch; user_data_dir only
  persists cookies/storage. We persist the fingerprint dict per profile
  and pass it back so one profile = one stable device.
- geoip=True aligns timezone/locale/geolocation/WebRTC IP to proxy exit.
- SOCKS5 with auth is supported via the launcher (Playwright alone refuses).
"""
from __future__ import annotations

import json
import os
import threading
from contextlib import contextmanager
from typing import Iterator, Optional

from ..profiles import secrets
from ..profiles.model import Profile


def _proxy_dict(profile: Profile) -> Optional[dict]:
    p = profile.proxy
    if p is None:
        return None
    proxy = {"server": f"{p.type}://{p.host}:{p.port}"}
    username = secrets.get_secret(p.username_ref)
    password = secrets.get_secret(p.password_ref)
    if username:
        proxy["username"] = username
    if password:
        proxy["password"] = password
    return proxy


_FP_LOCK = threading.Lock()
_FP_META_KEY = "_aifb_meta"


def _load_fingerprint(profile: Profile) -> Optional[dict]:
    """Existing fingerprint or None. Corrupt/mismatched = fail closed:
    silently regenerating would change the device identity."""
    if not profile.fingerprint_path.exists():
        return None
    try:
        data = json.loads(profile.fingerprint_path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        raise RuntimeError(
            f"fingerprint file unreadable/corrupt ({e}); refusing to silently "
            "regenerate a new device. Delete it explicitly to reset identity."
        ) from e
    if not isinstance(data, dict) or not data:
        raise RuntimeError("fingerprint file is not a non-empty object; refusing launch")
    meta = data.get(_FP_META_KEY) or {}
    if meta.get("os") and meta["os"] != profile.browser.os:
        raise RuntimeError(
            f"fingerprint was generated for os={meta['os']} but profile os="
            f"{profile.browser.os}; reset the fingerprint explicitly to change OS")
    payload = {k: v for k, v in data.items() if k != _FP_META_KEY}
    if not payload:
        raise RuntimeError(
            "fingerprint file has metadata but no payload; refusing to "
            "silently regenerate. Delete it explicitly to reset identity.")
    return payload


def ensure_fingerprint(profile: Profile) -> dict:
    """Generate once, persist atomically, replay forever."""
    with _FP_LOCK:
        existing = _load_fingerprint(profile)
        if existing:
            return existing
        from camoucat.fingerprints import generate_fingerprint

        profile.ensure_dirs()
        from ..profiles.templates import get_template
        tpl = get_template(profile.browser.template)
        screen = None
        if tpl:
            from camoucat.fingerprints import Screen
            screen = Screen(min_width=tpl.screen[0], max_width=tpl.screen[1],
                            min_height=tpl.screen[2], max_height=tpl.screen[3])
        # First generation downloads the fpgen model; transient network
        # failures (SSL EOF behind split-routing proxies) retry here
        # instead of failing the launch.
        last = None
        for attempt in range(3):
            try:
                fingerprint = generate_fingerprint(
                    os=profile.browser.os, screen=screen)
                break
            except Exception as e:
                last = e
                if attempt == 2:
                    raise RuntimeError(
                        f"fingerprint generation failed after retries: {e}"
                    ) from e
                import time
                time.sleep(2 * (attempt + 1))
        stored = dict(fingerprint)
        stored[_FP_META_KEY] = {"os": profile.browser.os, "schema": 1,
                                "template": profile.browser.template}
        tmp = profile.fingerprint_path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(stored, ensure_ascii=False), encoding="utf-8")
        try:
            tmp.chmod(0o600)
        except OSError:
            pass
        os.replace(tmp, profile.fingerprint_path)
        return fingerprint


def _resolve_exit_ip(profile: Profile) -> str:
    from ..sandbox import egress
    from ..sandbox.proxy import ProxyBridge

    p = profile.proxy
    assert p is not None
    if p.type != "socks5":
        raise RuntimeError("geoip exit resolution supports SOCKS5 upstreams only")
    bridge = ProxyBridge(
        p.host, p.port,
        username=secrets.get_secret(p.username_ref),
        password=secrets.get_secret(p.password_ref),
    ).start()
    try:
        result = egress.check_egress(bridge.url, p.expected_country)
    finally:
        bridge.stop()
    if not result.ok or not result.ip:
        raise RuntimeError(f"browser egress check failed, not launching: {result.error}")
    return result.ip


@contextmanager
def launch_context(profile: Profile, headless: bool = False,
                   ignore_https_errors: bool = False) -> Iterator:
    # headless=True (smoke/tests) forces native headless; otherwise the
    # profile's headless_mode decides.
    headless_value = True if headless else {
        "headed": False, "virtual": "virtual", "headless": True,
    }[profile.browser.headless_mode]
    """Yield a Playwright BrowserContext bound to the profile identity."""
    from camoucat.sync_api import Camoucat

    profile.ensure_dirs()
    kwargs = dict(
        persistent_context=True,
        user_data_dir=str(profile.browser_dir),
        headless=headless_value,
        os=profile.browser.os,
        telemetry=False,
        i_know_what_im_doing=True,
        ignore_https_errors=ignore_https_errors,
    )
    proxy = _proxy_dict(profile)
    if proxy:
        kwargs["proxy"] = proxy
        # Fail-closed is independent of geoip: verify exit before launch
        # whenever the profile demands it. Upstream geoip=True resolves
        # with local DNS (socks5, not socks5h) and breaks behind
        # intercepting DNS, so resolve via our bridge and pass the IP.
        if profile.proxy.fail_closed or profile.browser.geoip:
            exit_ip = _resolve_exit_ip(profile)
            if profile.browser.geoip:
                kwargs["geoip"] = exit_ip
    if profile.browser.locale:
        kwargs["locale"] = profile.browser.locale
    if profile.browser.timezone and not (proxy and profile.browser.geoip):
        # No top-level timezone kwarg upstream; raw config property it is.
        # With proxy+geoip the exit IP decides, which is more consistent.
        kwargs["config"] = {"timezone": profile.browser.timezone}
    kwargs["fingerprint"] = ensure_fingerprint(profile)
    with Camoucat(**kwargs) as context:
        yield context


def collect_fingerprint(page) -> dict:
    """Page-visible identity snapshot, for stability checks across launches."""
    return page.evaluate(
        """() => {
          const c = document.createElement('canvas');
          const gl = c.getContext('webgl') || c.getContext('webgl2');
          const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info');
          return {
            ua: navigator.userAgent,
            platform: navigator.platform,
            languages: navigator.languages,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
            screen: [screen.width, screen.height, screen.colorDepth],
            window: [innerWidth, innerHeight, outerWidth, outerHeight,
                     devicePixelRatio],
            webglAvailable: !!gl,
            cores: navigator.hardwareConcurrency,
            memory: navigator.deviceMemory || null,
            webglVendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : null,
            webglRenderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null,
          };
        }"""
    )


def first_page(context):
    """Reuse the persistent context's initial page instead of opening a
    second blank window next to it."""
    pages = getattr(context, "pages", None)
    return pages[0] if pages else context.new_page()
