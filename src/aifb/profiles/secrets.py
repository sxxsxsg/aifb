"""Credential references via OS keyring. No plaintext fallback."""
from __future__ import annotations
from typing import Optional
SERVICE = "aifb"
_UNSAFE = ("plaintext", "null", "fail", "chainer")

def _keyring():
    import keyring
    backend = keyring.get_keyring()
    name = f"{type(backend).__module__}.{type(backend).__name__}".lower()
    if any(b in name for b in _UNSAFE):
        raise RuntimeError(f"refusing unsafe keyring backend {name}; install a real OS keyring")
    return keyring

def set_secret(ref: str, value: str) -> None:
    if not ref:
        raise ValueError("empty credential reference")
    _keyring().set_password(SERVICE, ref, value)

def get_secret(ref: Optional[str]) -> Optional[str]:
    if not ref:
        return None
    value = _keyring().get_password(SERVICE, ref)
    if value is None:
        raise RuntimeError(f"credential reference not found in keyring: {ref}")
    return value

def delete_secret(ref: Optional[str]) -> None:
    if not ref:
        return
    try:
        _keyring().delete_password(SERVICE, ref)
    except Exception:
        pass
