"""Application data roots. Everything is injectable via env for tests/portability."""
from __future__ import annotations

import os
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "aifb"


def data_root() -> Path:
    override = os.environ.get("AIFB_HOME")
    root = Path(override) if override else Path(user_data_dir(APP_NAME))
    root.mkdir(parents=True, exist_ok=True)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    return root


def profiles_root() -> Path:
    root = data_root() / "profiles"
    root.mkdir(parents=True, exist_ok=True)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    return root


def db_path() -> Path:
    return data_root() / "aifb.sqlite3"
