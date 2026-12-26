"""Consistency self-check: the fingerprint story must not contradict itself.

Static checks run on the profile config; live checks compare what a page
actually sees (collect_fingerprint) against the profile's claims.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .model import Profile
from .templates import get_template

# timezone -> country, for the regions templates cover (extend as needed)
TZ_COUNTRY = {
    "Asia/Singapore": "SG", "Asia/Tokyo": "JP", "Asia/Kuala_Lumpur": "MY",
    "Asia/Shanghai": "CN", "Asia/Hong_Kong": "HK", "Asia/Taipei": "TW",
    "Europe/Berlin": "DE", "Europe/London": "GB", "Europe/Paris": "FR",
    "America/New_York": "US", "America/Chicago": "US",
    "America/Denver": "US", "America/Los_Angeles": "US",
    "Australia/Sydney": "AU",
}
OS_PLATFORM_HINTS = {
    "windows": ("win",), "macos": ("mac",), "linux": ("linux", "x11"),
}


@dataclass
class Issue:
    level: str  # error | warn
    message: str


def check_profile(profile: Profile, observed: Optional[dict] = None) -> List[Issue]:
    issues: List[Issue] = []
    b = profile.browser
    tpl = get_template(b.template)

    if tpl and tpl.os != b.os:
        issues.append(Issue("error",
                            f"template {tpl.id} is {tpl.os} but profile os={b.os}"))
    tz_country = TZ_COUNTRY.get(b.timezone or "")
    if b.locale and "-" in b.locale and tz_country:
        locale_country = b.locale.rsplit("-", 1)[-1].upper()
        if locale_country != tz_country:
            issues.append(Issue(
                "warn",
                f"locale {b.locale} country {locale_country} != timezone "
                f"{b.timezone} country {tz_country}"))
    if profile.proxy:
        expected = profile.proxy.expected_country
        if not expected:
            issues.append(Issue(
                "warn", "proxy has no expected_country; exit country is "
                        "verified for reachability only, not identity match"))
        elif tz_country and expected.upper() != tz_country:
            issues.append(Issue(
                "error",
                f"proxy expected_country {expected} != timezone country "
                f"{tz_country}; IP and clock will disagree"))
        if not profile.proxy.fail_closed:
            issues.append(Issue(
                "warn", "fail_closed is off; a dead proxy may fall back to "
                        "direct egress in the browser"))
    elif b.timezone and tz_country:
        issues.append(Issue(
            "warn", f"no proxy but timezone claims {tz_country}; the real "
                    "exit IP country must match or this is a tell"))
    if b.headless_mode == "headless":
        issues.append(Issue(
            "warn", "native headless: WebGL is null on GPU-less hosts"))
    elif b.headless_mode == "virtual":
        issues.append(Issue(
            "warn", "virtual display: WebGL renders llvmpipe on GPU-less "
                    "hosts, which reads as a server"))

    if observed:
        if b.timezone and observed.get("timezone") not in (None, b.timezone):
            # With proxy+geoip the exit decides; only flag without geoip.
            if not (profile.proxy and b.geoip):
                issues.append(Issue(
                    "error",
                    f"page timezone {observed.get('timezone')} != profile "
                    f"{b.timezone}"))
        platform = (observed.get("platform") or "").lower()
        hints = OS_PLATFORM_HINTS.get(b.os, ())
        if platform and hints and not any(h in platform for h in hints):
            issues.append(Issue(
                "error", f"page platform {platform!r} does not match os={b.os}"))
        if observed.get("webglAvailable") is False:
            issues.append(Issue(
                "warn", "page sees no WebGL context (headless/GPU-less tell)"))
        screen = observed.get("screen") or []
        if tpl and len(screen) >= 2:
            min_w, max_w, min_h, max_h = tpl.screen
            if not (min_w <= screen[0] <= max_w and min_h <= screen[1] <= max_h):
                issues.append(Issue(
                    "warn",
                    f"page screen {screen[0]}x{screen[1]} outside template "
                    f"{tpl.id} bounds"))
    return issues
