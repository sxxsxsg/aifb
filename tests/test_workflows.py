import pytest

from aifb.agent.workflows import get_workflow, list_workflows, save_workflow


def test_save_and_load(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    steps = [{"action": "goto", "url": "http://example.com"},
             {"action": "click", "index": 0, "label": "More"},
             {"action": "done", "answer": "ok"}]
    save_workflow("demo-flow", "open example", steps)
    wf = get_workflow("demo-flow")
    assert [s["action"] for s in wf.steps] == ["goto", "click"]
    assert list_workflows()[0].name == "demo-flow"


def test_bad_name_and_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    with pytest.raises(ValueError):
        save_workflow("Bad Name", "t", [{"action": "goto", "url": "x"}])
    with pytest.raises(ValueError):
        save_workflow("ok-name", "t", [{"action": "done", "answer": "x"}])
