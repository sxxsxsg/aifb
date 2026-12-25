import pytest

from aifb.profiles.model import BrowserConfig, CliConfig, Profile, ProxyConfig
from aifb.sandbox.env import STRIP_VARS, build_env
from aifb.sandbox.terminal import SandboxError, run_in_sandbox


@pytest.fixture()
def profile(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    return Profile(
        id="jp-work", name="JP",
        browser=BrowserConfig(locale="ja-JP", timezone="Asia/Tokyo"),
        cli=CliConfig(git_name="Alice", git_email="alice@example.com"),
    )


def test_env_isolation_and_stripping(profile):
    base = {k: "leak" for k in STRIP_VARS}
    base["PATH"] = "/usr/bin"
    base["https_proxy"] = "http://old:1234"
    env = build_env(profile, proxy_bridge_url="http://127.0.0.1:9999", base=base)
    for k in STRIP_VARS - {"GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL",
                           "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL",
                           "GIT_CONFIG_GLOBAL"}:
        assert k not in env
    # managed overrides point inside the profile, never at inherited values
    assert env["GIT_CONFIG_GLOBAL"].endswith("jp-work/gitconfig")
    assert env["HOME"].endswith("jp-work/home")
    assert env["CLAUDE_CONFIG_DIR"].endswith("jp-work/claude")
    assert env["CODEX_HOME"].endswith("jp-work/codex")
    assert env["ANTHROPIC_CONFIG_DIR"].endswith("jp-work/anthropic")
    # both cases, same value: Claude reads lowercase first, Codex uppercase
    assert env["HTTPS_PROXY"] == env["https_proxy"] == "http://127.0.0.1:9999"
    assert env["HTTP_PROXY"] == env["http_proxy"]
    assert env["TZ"] == "Asia/Tokyo"
    assert env["GIT_AUTHOR_EMAIL"] == "alice@example.com"
    assert env["PATH"] == "/usr/bin"


def test_env_no_proxy_clears_inherited(profile):
    env = build_env(profile, base={"HTTPS_PROXY": "http://x:1", "PATH": "/bin"})
    assert "HTTPS_PROXY" not in env


def test_fail_closed_unreachable_proxy(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFB_HOME", str(tmp_path))
    p = Profile(id="blocked", name="B",
                proxy=ProxyConfig(type="socks5", host="127.0.0.1", port=9,
                                  expected_country="JP"))
    with pytest.raises(SandboxError):
        run_in_sandbox(p, ["/usr/bin/true"], check=True)
