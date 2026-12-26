"""Fail-closed egress verification before launching a profile's CLI/browser.

The probe connects explicitly to the local bridge and tunnels; it never
consults environment proxy settings (NO_PROXY etc. cannot bypass it).
Any missing field or failure = not ok.
"""
from __future__ import annotations

import http.client
import json
import ssl
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

PROBE_URL = "https://ipinfo.io/json"
# Free probe endpoints rate-limit shared exits (HTTP 429); fall through
# to alternates before failing closed.
PROBE_URLS = [PROBE_URL, "https://ipwho.is/", "https://ipapi.co/json/"]
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


@dataclass
class EgressResult:
    ok: bool
    ip: Optional[str] = None
    country: Optional[str] = None
    error: Optional[str] = None


def check_egress(proxy_bridge_url: Optional[str],
                 expected_country: Optional[str] = None,
                 probe_url: Optional[str] = None,
                 timeout: float = 20.0) -> EgressResult:
    urls = [probe_url] if probe_url else PROBE_URLS
    last: Optional[EgressResult] = None
    for url in urls:
        result = _probe_once(proxy_bridge_url, expected_country, url, timeout)
        if result.ok or result.ip:
            # A definitive answer (ok, or country mismatch with a real IP)
            # is not retried against another endpoint.
            return result
        last = result
    return last or EgressResult(ok=False, error="egress probe failed")


def _probe_once(proxy_bridge_url: Optional[str],
                expected_country: Optional[str],
                probe_url: str, timeout: float) -> EgressResult:
    if not proxy_bridge_url:
        return EgressResult(ok=False, error="no proxy bridge; refusing direct egress")
    bridge = urlparse(proxy_bridge_url)
    probe = urlparse(probe_url)
    if bridge.hostname not in LOOPBACK or not bridge.port:
        return EgressResult(ok=False, error="proxy bridge must be loopback with a port")
    if probe.scheme != "https" or not probe.hostname:
        return EgressResult(ok=False, error="probe URL must be https")
    try:
        conn = http.client.HTTPSConnection(
            bridge.hostname, bridge.port, timeout=timeout,
            context=ssl.create_default_context())
        conn.set_tunnel(probe.hostname, probe.port or 443)
        path = probe.path or "/"
        if probe.query:
            path += "?" + probe.query
        conn.request("GET", path, headers={"Host": probe.hostname,
                                           "User-Agent": "aifb-egress-check"})
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        if resp.status != 200:
            return EgressResult(ok=False, error=f"egress probe HTTP {resp.status}")
        data = json.loads(body.decode("utf-8"))
    except Exception as e:
        return EgressResult(ok=False, error=f"egress probe failed: {e}")
    if not isinstance(data, dict):
        return EgressResult(ok=False, error="egress probe returned non-object JSON")
    ip = data.get("ip")
    country = data.get("country_code") or data.get("country")
    if not isinstance(ip, str) or not ip:
        return EgressResult(ok=False, error="egress probe missing ip")
    if expected_country:
        if not isinstance(country, str) or not country:
            return EgressResult(ok=False, ip=ip, error="egress probe missing country")
        if country.upper() != expected_country.upper():
            return EgressResult(ok=False, ip=ip, country=country,
                                error=f"exit country {country} != expected {expected_country}")
    return EgressResult(ok=True, ip=ip, country=country if isinstance(country, str) else None)
