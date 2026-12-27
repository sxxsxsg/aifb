from aifb.profiles.consistency import check_profile
from aifb.profiles.model import BrowserConfig, Profile, ProxyConfig
from aifb.profiles.templates import TEMPLATES, get_template


def test_templates_coherent():
    assert len(TEMPLATES) >= 10
    for t in TEMPLATES.values():
        p = Profile(id="tpl-test", name="T",
                    proxy=ProxyConfig(host="127.0.0.1", port=1080,
                                      expected_country=t.country),
                    browser=BrowserConfig(os=t.os, locale=t.locale,
                                          timezone=t.timezone, template=t.id))
        errors = [i for i in check_profile(p) if i.level == "error"]
        assert errors == [], (t.id, errors)


def test_country_mismatch_is_error():
    p = Profile(id="mismatch", name="M",
                proxy=ProxyConfig(host="127.0.0.1", port=1080,
                                  expected_country="US"),
                browser=BrowserConfig(os="linux", locale="ja-JP",
                                      timezone="Asia/Tokyo"))
    assert any(i.level == "error" for i in check_profile(p))


def test_live_observed_mismatch():
    p = Profile(id="live-test", name="L",
                browser=BrowserConfig(os="windows", timezone="Asia/Tokyo"))
    issues = check_profile(p, {"timezone": "America/New_York",
                               "platform": "Linux x86_64",
                               "webglAvailable": False})
    levels = [i.level for i in issues]
    assert levels.count("error") == 2 and "warn" in levels


def test_unknown_template_rejected():
    try:
        get_template("nope")
        assert False
    except ValueError:
        pass
