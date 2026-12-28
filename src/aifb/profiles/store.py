"""SQLite-backed profile store. Metadata only; no credential values."""
from __future__ import annotations

import json
import shutil
import sqlite3
import threading
from pathlib import Path
from typing import List, Optional

from .. import config
from . import secrets
from .model import Profile

_SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


class ProfileStore:
    def __init__(self, path: Optional[Path] = None):
        self.path = path or config.db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # API serves from worker threads; serialize access with a lock.
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        with self._lock:
            self._conn.execute(_SCHEMA)
            self._conn.commit()
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    def create(self, profile: Profile) -> Profile:
        if profile.root.exists() and any(profile.root.iterdir()):
            raise ValueError(
                f"leftover files for profile {profile.id}; refusing to inherit "
                "a previous identity (delete/purge it first)")
        profile.ensure_dirs()
        with self._lock:
            try:
                self._conn.execute(
                    "INSERT INTO profiles (id, name, data) VALUES (?, ?, ?)",
                    (profile.id, profile.name, profile.model_dump_json()),
                )
                self._conn.commit()
            except sqlite3.IntegrityError as e:
                self._conn.rollback()
                shutil.rmtree(profile.root, ignore_errors=True)
                raise ValueError(f"profile already exists: {profile.id}") from e
            except Exception:
                self._conn.rollback()
                shutil.rmtree(profile.root, ignore_errors=True)
                raise
        return profile

    def get(self, profile_id: str) -> Optional[Profile]:
        with self._lock:
            row = self._conn.execute(
                "SELECT data FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
        return Profile.model_validate_json(row[0]) if row else None

    def list(self) -> List[Profile]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT data FROM profiles ORDER BY created_at, id"
            ).fetchall()
        return [Profile.model_validate_json(r[0]) for r in rows]

    def delete(self, profile_id: str) -> bool:
        profile = self.get(profile_id)
        if profile is None:
            return False
        # Files first: if removal fails (e.g. browser still holding the
        # directory on Windows) the profile stays listed and deletable
        # again, instead of vanishing from the DB with files left behind.
        if profile.root.exists():
            shutil.rmtree(profile.root)
        if profile.proxy:
            secrets.delete_secret(profile.proxy.username_ref)
            secrets.delete_secret(profile.proxy.password_ref)
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM profiles WHERE id = ?", (profile_id,))
            self._conn.commit()
        return cur.rowcount > 0

    def export_json(self, profile_id: str) -> str:
        p = self.get(profile_id)
        if p is None:
            raise KeyError(profile_id)
        return json.dumps(p.model_dump(), ensure_ascii=False, indent=2)
