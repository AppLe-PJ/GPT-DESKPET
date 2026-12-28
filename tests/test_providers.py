import sys
from time import time

from PySide6.QtCore import QEventLoop, QTimer

from astra import browser, providers
from astra.meters import QuotaDialog
from astra.quota import Quotas


def test_codex_windows_dont_use_review_limits():
    result = {
        "rateLimits": {"limitId": "review", "primary": {"usedPercent": 99}},
        "rateLimitsByLimitId": {
            "codex": {
                "primary": {"usedPercent": 12, "windowDurationMins": 300},
                "secondary": {"usedPercent": 100, "windowDurationMins": 10080},
            }
        },
    }
    assert providers.codex_limits(result) == [("5 小時上限", 88, 0), ("每週上限", 0, 0)]
    assert not providers.codex_limits({"rateLimits": result["rateLimits"]})
    assert not providers.codex_limits({"rateLimits": {"primary": {"usedPercent": -1}}})


def test_gemini_zero_and_missing():
    data = {
        "buckets": [
            {"modelId": "gemini-pro", "remainingFraction": 0},
            {"modelId": "gemini-flash", "remainingFraction": 0.35},
            {"modelId": "gemini-unknown"},
            {"modelId": "gemini-limited", "remainingFraction": 2},
        ]
    }
    assert providers.gemini_limits(data) == [("gemini-pro", 0, 0), ("gemini-flash", 35, 0)]


def test_cli_roundtrip_with_fixtures(settings, app, monkeypatch, tmp_path):
    fake = tmp_path / "server.py"
    fake.write_text(
        """
import sys,json
assert json.loads(input())['method']=='initialize'
print(json.dumps({'id': 1,'result': {}}),flush=True)
assert json.loads(input())['method']=='initialized'
assert json.loads(input())['method']=='account/rateLimits/read'
data={'rateLimits':{'primary':{'usedPercent':12},'secondary':{'usedPercent':41}}}
data['rateLimits'].update({'planType': 'pro', 'credits': {'balance':'456.00'}})
print(json.dumps({'id':2,'result':data}),flush=True)
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(providers, "command", lambda key: [sys.executable, str(fake)])
    quotas = Quotas(settings)
    loop = QEventLoop()
    quotas.changed.connect(lambda: None if quotas.jobs else loop.quit())
    quotas.enable_auto("openai")
    QTimer.singleShot(5000, loop, loop.quit)
    loop.exec()
    reading = quotas.read("openai")
    assert reading.title == "Codex"
    assert reading.remaining == 59
    assert [r[1] for r in reading.rows] == [88, 59]
    assert reading.points == "456" and reading.plan == "Pro"
    quotas.shutdown()


def test_modes_and_failed_login(settings, app, monkeypatch):
    monkeypatch.setattr(providers, "command", lambda key: None)
    quotas = Quotas(settings)
    browser.store({"product": "gemini", "rows": [{"kind": "current", "remaining": 70}]}, quotas.folder)
    edit = QuotaDialog("gemini", quotas, None)
    edit.mode.setCurrentIndex(1)
    edit.save()
    assert quotas.read("gemini").remaining is None
    assert quotas.read("gemini").title == "Gemini CLI"
    quotas.received("gemini", [("gemini-a", 62, 0), ("gemini-b", 13, int(time()) - 50)], "")
    assert quotas.read("gemini").remaining == 62
    quotas.use_browser("gemini")
    assert quotas.read("gemini").remaining == 70


def test_only_use_bundled_cli(tmp_path):
    (tmp_path / "Codex.exe").touch()
    assert providers.bundled_codex(tmp_path) is None
    cli = tmp_path / "app/resources/codex.exe"
    cli.parent.mkdir(parents=True)
    cli.touch()
    assert providers.bundled_codex(tmp_path) == [str(cli), "app-server"]
