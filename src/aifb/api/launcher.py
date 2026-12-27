"""Browser launch registry: one running context per profile.

Each launch owns a thread holding the Playwright context open until
closed. Fail-closed egress verification happens inside launch_context.
"""
from __future__ import annotations

import threading
from typing import Dict

from ..profiles.model import Profile


class Launcher:
    def __init__(self):
        self._running: Dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    def status(self, profile_id: str) -> bool:
        with self._lock:
            return profile_id in self._running

    def launch(self, profile: Profile, url: str = "about:blank") -> None:
        with self._lock:
            if profile.id in self._running:
                raise ValueError(f"profile {profile.id} already running")
            stop = threading.Event()
            self._running[profile.id] = stop
        ready = threading.Event()
        error: Dict[str, Exception] = {}

        def run():
            try:
                from ..browser.camoucat_adapter import first_page, launch_context
                with launch_context(profile) as context:
                    page = first_page(context)
                    if url != "about:blank":
                        page.goto(url)
                    ready.set()
                    while not stop.wait(timeout=1):
                        if not context.pages:
                            break  # user closed the browser window
            except Exception as e:  # surfaced to the API caller below
                import traceback
                traceback.print_exc()
                error["e"] = RuntimeError(
                    f"{e}\n" + "".join(traceback.format_exception(e)))
                ready.set()
            finally:
                with self._lock:
                    self._running.pop(profile.id, None)

        threading.Thread(target=run, daemon=True).start()
        if not ready.wait(timeout=900):  # first launch may download the engine
            stop.set()
            raise TimeoutError("browser launch timed out")
        if "e" in error:
            raise RuntimeError(str(error["e"]))

    def close(self, profile_id: str) -> bool:
        with self._lock:
            stop = self._running.get(profile_id)
        if stop is None:
            return False
        stop.set()
        return True
