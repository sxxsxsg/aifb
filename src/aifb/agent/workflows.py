"""Workflow recording & replay.

A successful agent run's action list becomes a workflow. Click/type
actions carry the element label seen at record time, so replay matches
by label first (survives layout shifts) and falls back to the index.
Replay keeps the same safety rails: password/captcha/payment pages stop
for a human.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from .. import config
from ..profiles.model import Profile
from .browser_agent import HUMAN_MARKERS, SELECTOR, SNAPSHOT_JS

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


@dataclass
class Workflow:
    name: str
    task: str
    steps: List[dict] = field(default_factory=list)


def _path() -> Path:
    return config.data_root() / "workflows.json"


def _load_all() -> dict:
    path = _path()
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_workflow(name: str, task: str, steps: List[dict]) -> Workflow:
    if not _NAME_RE.match(name):
        raise ValueError("workflow name must be lowercase slug")
    recorded = [s for s in steps if s.get("action") not in ("done", "ask_human")]
    if not recorded:
        raise ValueError("no recordable steps")
    wf = Workflow(name=name, task=task, steps=recorded)
    all_wf = _load_all()
    all_wf[name] = {"task": task, "steps": recorded}
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(all_wf, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(_path())
    return wf


def list_workflows() -> List[Workflow]:
    return [Workflow(name=n, task=v["task"], steps=v["steps"])
            for n, v in sorted(_load_all().items())]


def get_workflow(name: str) -> Optional[Workflow]:
    data = _load_all().get(name)
    return Workflow(name=name, task=data["task"], steps=data["steps"]) if data else None


def _find_element(page, step: dict):
    # SNAPSHOT_JS tags visible elements with data-aifb-idx matching the
    # snapshot index, so label/index lookup hits the same element set.
    snap = page.evaluate(SNAPSHOT_JS)
    label = (step.get("label") or "").strip().lower()
    if label:
        for info in snap["elements"]:
            if info["label"].strip().lower() == label:
                el = page.query_selector(
                    f'[data-aifb-idx="{info["index"]}"]')
                if el is not None:
                    return el
    index = step.get("index")
    if index is not None:
        el = page.query_selector(f'[data-aifb-idx="{index}"]')
        if el is not None:
            return el
    raise LookupError(f"element not found for step {step}")


def replay(profile: Profile, workflow: Workflow) -> dict:
    from ..browser.camoucat_adapter import first_page, launch_context

    done_steps = []
    with launch_context(profile) as context:
        page = first_page(context)
        for step in workflow.steps:
            snap = page.evaluate(SNAPSHOT_JS)
            text_low = (snap["text"] or "").lower()
            if snap["hasPassword"] or any(m in text_low for m in HUMAN_MARKERS):
                return {"status": "ask_human", "steps": done_steps,
                        "answer": "human takeover required before step "
                                  f"{len(done_steps) + 1}"}
            kind = step.get("action")
            if kind == "goto":
                page.goto(step["url"], timeout=60000)
            elif kind == "click":
                _find_element(page, step).click(timeout=10000, no_wait_after=True)
            elif kind == "type":
                el = _find_element(page, step)
                el.fill(step.get("text", ""))
                if step.get("submit"):
                    el.press("Enter")
            elif kind == "scroll":
                page.mouse.wheel(0, 800 if step.get("direction") != "up" else -800)
            elif kind == "wait":
                page.wait_for_timeout(min(float(step.get("seconds", 2)), 10) * 1000)
            else:
                return {"status": "error", "steps": done_steps,
                        "answer": f"unknown action {kind}"}
            try:
                page.wait_for_load_state("domcontentloaded", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(800)
            done_steps.append(step)
    return {"status": "done", "steps": done_steps,
            "answer": f"replayed {len(done_steps)} steps"}
