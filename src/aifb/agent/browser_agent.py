"""Natural-language browser agent bound to one identity profile.

Loop: snapshot page (interactive elements, indexed) -> LLM picks one JSON
action -> execute -> repeat. Safety rails:
- Password fields, captchas and payment pages pause for a human
  (ask_human); the agent never types credentials or pays.
- Step budget is hard; every action is logged for replay/audit.
- The browser is the profile's own context: same fingerprint, proxy
  egress (fail-closed) and cookies as manual use.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from ..profiles.model import Profile
from .llm import LlmClient

SYSTEM = """You operate a web browser for the user. Each turn you get the
page URL, title, visible text excerpt and numbered interactive elements.
Reply with exactly one JSON object, no prose:
{"action":"goto","url":"https://..."}
{"action":"click","index":N}
{"action":"type","index":N,"text":"...","submit":true|false}
{"action":"scroll","direction":"down"|"up"}
{"action":"wait","seconds":2}
{"action":"done","answer":"what you found / did"}
{"action":"ask_human","reason":"captcha/password/payment/ambiguity"}
Rules: never enter passwords, payment details or solve captchas - use
ask_human. Prefer the fewest steps. If the task is complete, done."""

SNAPSHOT_JS = """() => {
  const els = [...document.querySelectorAll(
    'a,button,input,select,textarea,[role=button]')].filter(e => {
      const r = e.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    }).slice(0, 80);
  return {
    url: location.href, title: document.title,
    text: document.body ? document.body.innerText.slice(0, 3000) : '',
    hasPassword: !!document.querySelector('input[type=password]'),
    elements: els.map((e, i) => { e.setAttribute('data-aifb-idx', i); return ({
      index: i, tag: e.tagName.toLowerCase(),
      type: e.getAttribute('type') || '',
      label: (e.innerText || e.value || e.placeholder ||
              e.getAttribute('aria-label') || '').trim().slice(0, 80),
    }); }),
  };
}"""
SELECTOR = "a,button,input,select,textarea,[role=button]"
HUMAN_MARKERS = ("captcha", "verify you are human", "card number",
                 "payment", "验证码", "人机验证")


@dataclass
class AgentResult:
    status: str  # done | ask_human | step_limit | error
    answer: str = ""
    steps: List[dict] = field(default_factory=list)


def _parse_action(raw: str) -> dict:
    start = raw.find("{")
    if start < 0:
        raise ValueError(f"LLM did not return JSON: {raw[:200]}")
    action, _ = json.JSONDecoder().raw_decode(raw[start:])
    if not isinstance(action, dict):
        raise ValueError("LLM action is not a JSON object")
    return action


def run_agent(profile: Profile, task: str, llm: LlmClient,
              max_steps: int = 25,
              on_step: Optional[Callable[[dict], None]] = None,
              on_pause: Optional[Callable[[str], bool]] = None) -> AgentResult:
    """on_pause(reason) -> True to resume after human takeover, False to
    stop. Without it, ask_human ends the run (browser closes). With it,
    the browser stays open while the human acts."""
    from ..browser.camoucat_adapter import first_page, launch_context

    result = AgentResult(status="step_limit")
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Task: {task}"}]
    with launch_context(profile) as context:
        page = first_page(context)
        for _ in range(max_steps):
            snap = page.evaluate(SNAPSHOT_JS)
            text_low = (snap["text"] or "").lower()
            if snap["hasPassword"] or any(m in text_low for m in HUMAN_MARKERS):
                reason = ("page asks for password/captcha/payment; "
                          "human takeover required")
                if on_pause and on_pause(reason):
                    messages.append({"role": "user", "content":
                                     "human completed the takeover; continue"})
                    continue
                result.status, result.answer = "ask_human", reason
                return result
            messages.append({"role": "user", "content": json.dumps(snap)})
            try:
                action = _parse_action(llm.chat(messages))
            except Exception as e:
                result.status, result.answer = "error", str(e)
                return result
            if action.get("action") in ("click", "type"):
                idx = action.get("index")
                if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0:
                    action = {"action": "ask_human",
                              "reason": f"invalid element index {idx!r}"}
                els = snap.get("elements") or []
                if isinstance(idx, int) and 0 <= idx < len(els):
                    action["label"] = els[idx]["label"]
            messages.append({"role": "assistant",
                             "content": json.dumps(action)})
            result.steps.append(action)
            if on_step:
                on_step(action)
            kind = action.get("action")
            try:
                if kind == "done":
                    result.status = "done"
                    result.answer = action.get("answer", "")
                    return result
                if kind == "ask_human":
                    reason = action.get("reason", "")
                    if on_pause and on_pause(reason):
                        messages.append({"role": "user", "content":
                                         "human completed the takeover; "
                                         "continue"})
                        continue
                    result.status, result.answer = "ask_human", reason
                    return result
                if kind == "goto":
                    if not str(action.get("url", "")).startswith(
                            ("https://", "http://")):
                        raise ValueError("goto only allows http(s) URLs")
                    page.goto(action["url"], timeout=60000)
                elif kind == "click":
                    page.query_selector(
                        f'[data-aifb-idx="{action["index"]}"]').click(
                        timeout=10000, no_wait_after=True)
                elif kind == "type":
                    el = page.query_selector(
                        f'[data-aifb-idx="{action["index"]}"]')
                    el.fill(action.get("text", ""))
                    if action.get("submit"):
                        el.press("Enter")
                elif kind == "scroll":
                    page.mouse.wheel(
                        0, 800 if action.get("direction") != "up" else -800)
                elif kind == "wait":
                    page.wait_for_timeout(
                        min(float(action.get("seconds", 2)), 10) * 1000)
                else:
                    result.status, result.answer = "error", f"unknown action {kind}"
                    return result
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=15000)
                except Exception:
                    pass
                page.wait_for_timeout(800)
            except Exception as e:
                messages.append({"role": "user",
                                 "content": f"action failed: {e}; try another way"})
    return result
