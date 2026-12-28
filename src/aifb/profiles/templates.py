"""Curated device templates: consistency over randomness.

A template pins the OS family and screen bounds the fingerprint generator
may draw from, plus a coherent locale/timezone/country triple. Templates
are starting points; the per-profile fingerprint is still generated once
and persisted (one profile = one device).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class DeviceTemplate:
    id: str
    label: str
    os: str  # windows | macos | linux
    screen: Tuple[int, int, int, int]  # min_w, max_w, min_h, max_h
    locale: Optional[str] = None
    timezone: Optional[str] = None
    country: Optional[str] = None  # expected proxy exit country


TEMPLATES: Dict[str, DeviceTemplate] = {t.id: t for t in [
    DeviceTemplate("win-office-sg", "Windows office desktop, Singapore",
                   "windows", (1600, 1920, 900, 1080),
                   "en-SG", "Asia/Singapore", "SG"),
    DeviceTemplate("win-laptop-sg", "Windows laptop, Singapore",
                   "windows", (1280, 1536, 720, 864),
                   "en-SG", "Asia/Singapore", "SG"),
    DeviceTemplate("win-office-jp", "Windows office desktop, Japan",
                   "windows", (1600, 1920, 900, 1080),
                   "ja-JP", "Asia/Tokyo", "JP"),
    DeviceTemplate("win-office-us", "Windows office desktop, US",
                   "windows", (1600, 2560, 900, 1440),
                   "en-US", "America/New_York", "US"),
    DeviceTemplate("win-office-de", "Windows office desktop, Germany",
                   "windows", (1600, 1920, 900, 1080),
                   "de-DE", "Europe/Berlin", "DE"),
    DeviceTemplate("macbook-sg", "MacBook, Singapore",
                   "macos", (1280, 1728, 800, 1117),
                   "en-SG", "Asia/Singapore", "SG"),
    DeviceTemplate("macbook-jp", "MacBook, Japan",
                   "macos", (1280, 1728, 800, 1117),
                   "ja-JP", "Asia/Tokyo", "JP"),
    DeviceTemplate("macbook-us", "MacBook, US",
                   "macos", (1280, 1728, 800, 1117),
                   "en-US", "America/Los_Angeles", "US"),
    DeviceTemplate("linux-desktop-sg", "Linux desktop, Singapore",
                   "linux", (1600, 2560, 900, 1440),
                   "en-SG", "Asia/Singapore", "SG"),
    DeviceTemplate("linux-laptop-my", "Linux laptop, Malaysia",
                   "linux", (1280, 1920, 720, 1080),
                   "en-MY", "Asia/Kuala_Lumpur", "MY"),
]}


def get_template(template_id: Optional[str]) -> Optional[DeviceTemplate]:
    if not template_id:
        return None
    if template_id not in TEMPLATES:
        raise ValueError(
            f"unknown template {template_id!r}; choices: {sorted(TEMPLATES)}")
    return TEMPLATES[template_id]
