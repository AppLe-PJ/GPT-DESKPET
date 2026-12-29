"""Quota synchronization fixtures. No account, credentials, web traffic or chats."""

import json
import sys
from time import time

from PySide6.QtTest import QTest

from astra import browser, providers, quota
from astra.meters import QuotaDialog, QuotaHint
from astra.quota import Quotas


def sample(used, ident="codex"):
    return {"rateLimits": {"limitId": ident, "planType": "pro",
                           "primary": {"usedPercent": used, "windowDurationMins": 10080}}}


def test_reset_credit_summary_and_expiration(app):
    assert providers.reset_credits({}) == {}
    assert providers.reset_credits({"rateLimitResetCredits": {"availableCount": True}}) == {}
    data = sample(3)
    data["rateLimitResetCredits"] = {"availableCount": 0, "credits": None}
    assert providers.codex_info(data)["resets"] == 0
    deadline = int(time()) + 600
    data["rateLimitResetCredits"] = {
        "availableCount": 5,
        "credits": [
            {"id": "do-not-store", "status": "available", "expiresAt": deadline + 99},
            {"status": "available", "expiresAt": deadline},
            {"status": "used", "expiresAt": deadline - 100},
        ],
    }
    info = providers.codex_info(data)
    assert info == {"plan": "Pro", "points": "", "resets": 5, "expires": deadline}
    rows = providers.codex_limits(data)
    reading = quota.limits("Codex", rows, time(), "本機", info)
    hint = QuotaHint(None)
    hint.set_reading(reading)
    assert "5 張" in hint.text() and quota.stamp(deadline) in hint.text()
    assert reading.remaining == 97
    info["expires"] = int(time()) - 1
    assert quota.limits("Codex", rows, time(), "本機", info).resets is None
    hint.close()


def test_persistent_stdio_reuses_child_and_stops_on_source_change(app, settings, monkeypatch, tmp_path):
    stub = tmp_path / "server.py"
    log = tmp_path / "requests.txt"
    stub.write_text("""
import json,sys
def receive():
    message = json.loads(input())
    with open(sys.argv[1], 'a') as f:
        print(message['method'],file=f)
    return message
def send(obj):
    print(json.dumps(obj),flush=True)
def result(n):
    return {'rateLimits':{'limitId':'codex', 'primary':{'usedPercent':n}}}
assert receive()['method']=='initialize'
send({'id':1,'result':{}})
assert receive()['method']=='initialized'
req=receive()
send({'id':req['id'],'result':dict(result(10),rateLimitResetCredits={'availableCount':3})})
send({'method':'account/rateLimits/updated','params':result(24)})
req=receive()
send({'id':req['id'],'result':result(29)})
sys.stdin.read()
""", encoding="utf8")
    monkeypatch.setattr(providers, "command", lambda k: [sys.executable, str(stub), str(log)])
    q = Quotas(settings)
    try:
        q.enable_auto("openai")
        for _ in range(250):
            QTest.qWait(20)
            if q.read("openai").remaining == 76:
                break
        assert q.read("openai").remaining == 76
        assert q.read("openai").resets == 3
        session = q.session
        q.request("openai")
        q.request("openai")
        for _ in range(250):
            QTest.qWait(20)
            if not q.jobs:
                break
        assert q.read("openai").remaining == 71 and q.session is session
        assert log.read_text().splitlines() == [
            "initialize", "initialized", "account/rateLimits/read", "account/rateLimits/read"
        ]
        q.use_browser("openai", "chatgpt")
        assert session.completed and q.session is None and not q.jobs
        assert q.read("openai").remaining is None
    finally:
        q.shutdown()


def test_notifications_and_account_change(settings, app, monkeypatch):
    sent = []
    monkeypatch.setattr(providers.Fetch, "start", lambda self: self.initialize())
    monkeypatch.setattr(providers.Fetch, "send", lambda self, data: sent.append(data))
    q = Quotas(settings)
    try:
        q.enable_auto("openai")
        feed = q.session.codex_message
        feed({"id": 1, "result": {}})
        first = sample(17)
        first["rateLimits"]["secondary"] = {"usedPercent": 5, "windowDurationMins": 300}
        feed({"id": 2, "result": first})
        feed({"method": "account/rateLimits/updated", "params": sample(98, "review")})
        assert q.read("openai").remaining == 83
        q.request("openai")
        feed({"method": "account/rateLimits/updated", "params": sample(30)})
        feed({"id": 3, "result": sample(20)})
        assert q.read("openai").remaining == 70
        assert [row[1] for row in q.read("openai").rows] == [70, 95]
        q.request("openai")
        feed({"method": "account/updated", "params": {}})
        assert q.read("openai").remaining is None
        feed({"id": 4, "result": sample(31)})
        assert q.read("openai").remaining is None
        feed({"id": 5, "result": sample(2)})
        assert q.read("openai").remaining == 98
        q.request("openai")
        feed({"id": 6, "error": {"message": "authentication required"}})
        assert q.read("openai").remaining is None
        assert not q.jobs
    finally:
        q.shutdown()


def test_cadence_failure_and_recovery(settings, app, monkeypatch):
    clock = [1_800_000_000]
    monkeypatch.setattr(quota, "time", lambda: clock[0])
    monkeypatch.setattr(quota, "idle_seconds", lambda: 0)
    q = Quotas(settings)
    settings.setValue("auto/openai", True)
    calls = []
    monkeypatch.setattr(q, "request", lambda key: calls.append(key))
    rows = [("weekly", 71, 0)]
    q.received("openai", rows, "")
    clock[0] += 14
    q.viewed("openai")
    assert not calls
    clock[0] += 1
    q.viewed("openai")
    assert calls.pop() == "openai"
    clock[0] += 44
    q.tick()
    assert not calls
    clock[0] += 1
    q.tick()
    assert calls.pop() == "openai"
    monkeypatch.setattr(quota, "idle_seconds", lambda: 300)
    clock[0] += 239
    q.tick()
    assert not calls
    clock[0] += 1
    q.tick()
    assert calls.pop() == "openai"
    q.received("openai", [], "斷線", {"transient": True})
    assert q.read("openai").stale and q.read("openai").remaining == 71
    clock[0] += 29
    q.tick()
    assert not calls
    clock[0] += 1
    q.tick()
    assert calls.pop() == "openai"
    clock[0] += 1470
    assert q.read("openai").remaining is None
    q.received("openai", rows, "", {"resets": 2, "expires": clock[0]+8})
    assert not q.read("openai").stale
    clock[0] += 9
    q.tick()
    assert calls.pop() == "openai"
    assert q.read("openai").resets is None
    q.shutdown()


def test_web_products_stay_separate_and_migrate(settings, app, tmp_path):
    def packet(name, amount):
        return {"product": name, "rows": [{"kind": "weekly", "remaining": amount}]}
    legacy = dict(packet("codex", 22), at=int(time()) - 20)
    (tmp_path / "chrome-openai.json").write_text(json.dumps(legacy))
    q = Quotas(settings)
    assert q.web_product("openai") == "codex"
    browser.store(packet("chatgpt", 93), tmp_path)
    q.tick()
    assert q.read("openai").remaining == 22
    browser.store(packet("codex", 10), tmp_path)
    q.tick()
    assert q.read("openai").remaining == 10
    form = QuotaDialog("openai", q, None)
    assert form.mode.currentIndex() == 2
    form.close()
    q.use_browser("openai", "chatgpt")
    assert q.read("openai").remaining == 93
    assert q.read("openai").title == "ChatGPT"
    q.shutdown()
