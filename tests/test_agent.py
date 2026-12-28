import contextlib

from aifb.agent import browser_agent
from aifb.agent.browser_agent import _parse_action, run_agent
from aifb.profiles.model import Profile


def test_parse_action():
    assert _parse_action('{"action":"done","answer":"ok"}')["answer"] == "ok"
    assert _parse_action('noise {"action":"wait","seconds":1} tail')


class FakePage:
    def __init__(self, snap):
        self.snap = snap
    def goto(self, url, timeout=None): pass
    def evaluate(self, js): return self.snap
    def wait_for_timeout(self, ms): pass


class FakeLlm:
    def __init__(self, replies): self.replies = list(replies)
    def chat(self, messages): return self.replies.pop(0)


def _patch(monkeypatch, snap):
    @contextlib.contextmanager
    def fake_launch(profile):
        class Ctx:
            def new_page(self): return FakePage(snap)
        yield Ctx()
    monkeypatch.setattr("aifb.browser.camoucat_adapter.launch_context",
                        fake_launch)


def test_agent_done(monkeypatch):
    _patch(monkeypatch, {"url": "about:blank", "title": "", "text": "hi",
                         "hasPassword": False, "elements": []})
    r = run_agent(Profile(id="agent-test", name="A"), "say hi",
                  FakeLlm(['{"action":"done","answer":"hi"}']))
    assert r.status == "done" and r.answer == "hi"


def test_agent_human_takeover_on_password(monkeypatch):
    _patch(monkeypatch, {"url": "https://x/login", "title": "Login",
                         "text": "sign in", "hasPassword": True,
                         "elements": []})
    r = run_agent(Profile(id="agent-test", name="A"), "log in", FakeLlm([]))
    assert r.status == "ask_human"


def test_agent_pause_resume_keeps_browser(monkeypatch):
    snaps = [
        {"url": "https://x/login", "title": "Login", "text": "sign in",
         "hasPassword": True, "elements": []},
        {"url": "https://x/home", "title": "Home", "text": "welcome",
         "hasPassword": False, "elements": []},
    ]
    class SeqPage(FakePage):
        def evaluate(self, js): return snaps.pop(0)
    @contextlib.contextmanager
    def fake_launch(profile):
        class Ctx:
            def new_page(self): return SeqPage(None)
        yield Ctx()
    monkeypatch.setattr("aifb.browser.camoucat_adapter.launch_context",
                        fake_launch)
    paused = []
    r = run_agent(Profile(id="agent-test", name="A"), "log in",
                  FakeLlm(['{"action":"done","answer":"in"}']),
                  on_pause=lambda reason: paused.append(reason) or True)
    assert paused and r.status == "done" and r.answer == "in"
