import os

import pytest

from aifb.profiles.model import Profile
from aifb.profiles.store import ProfileStore


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    return ProfileStore(path=tmp_path / "db.sqlite3")


def test_create_get_list_delete(store):
    p = store.create(Profile(id="jp-work", name="JP Work"))
    assert store.get("jp-work").seed == p.seed
    assert [x.id for x in store.list()] == ["jp-work"]
    assert store.delete("jp-work") is True
    assert store.get("jp-work") is None


def test_duplicate_rejected(store):
    store.create(Profile(id="demo-1", name="a"))
    with pytest.raises(ValueError):
        store.create(Profile(id="demo-1", name="b"))


def test_bad_id_rejected():
    with pytest.raises(Exception):
        Profile(id="Bad ID!", name="x")


def test_isolation_dirs(store, tmp_path):
    a = store.create(Profile(id="alice", name="Alice"))
    b = store.create(Profile(id="bob", name="Bob"))
    for attr in ("browser_dir", "claude_dir", "codex_dir", "anthropic_dir"):
        assert getattr(a, attr) != getattr(b, attr)
        assert getattr(a, attr).is_dir()
    if os.name == "posix":
        assert oct(a.root.stat().st_mode)[-3:] == "700"
