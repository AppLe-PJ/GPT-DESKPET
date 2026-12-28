import hashlib
import json
import struct
from base64 import b64decode
from io import BytesIO
from pathlib import Path
from time import time

from astra import browser
from astra.quota import Quotas

EXAMPLE = {
    "product": "gemini",
    "plan": "Pro",
    "rows": [{"kind": "current", "remaining": 87}, {"kind": "weekly", "remaining": 98}],
}


def test_chrome_identity_and_permissions():
    path = Path(__file__).resolve().parents[1] / "chrome" / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(b64decode(manifest["key"])).hexdigest()
    ext_id = "".join(chr(ord("a") + int(c, 16)) for c in digest[:32])
    assert browser.ORIGIN == f"chrome-extension://{ext_id}/"
    assert set(manifest["permissions"]) == {"nativeMessaging", "storage"}
    assert set(manifest["content_scripts"][0]["matches"]) == {
        "https://gemini.google.com/*",
        "https://chatgpt.com/*",
    }


def test_native_message_is_sanitized_and_expires(tmp_path, settings, app):
    out = BytesIO()
    packet = json.dumps(dict(EXAMPLE, unwanted="ignore this")).encode()
    browser.receive(BytesIO(struct.pack("<I", len(packet)) + packet), out, tmp_path)
    data = out.getvalue()
    assert len(data) - 4 == struct.unpack("<I", data[:4])[0]
    assert json.loads(data[4:]) == {"ok": True}
    path = tmp_path / "chrome-gemini.json"
    assert "unwanted" not in json.loads(path.read_bytes())
    quotas = Quotas(settings)
    reading = quotas.read("gemini")
    assert reading.remaining == 87 and reading.plan == "Pro"
    assert [row[0] for row in reading.rows] == ["目前用量", "每週上限"]
    path.write_text(json.dumps(dict(EXAMPLE, at=int(time()) - 3601)), encoding="utf-8")
    quotas.tick()
    assert quotas.read("gemini").remaining is None
    assert quotas.read("gemini").subtitle == "待更新"
    quotas.shutdown()


def test_invalid_packet_does_not_overwrite(tmp_path):
    browser.store(EXAMPLE, tmp_path)
    for value in [None, True, 101, -1, "23", float("nan")]:
        data = json.dumps(dict(EXAMPLE, rows=[{"kind": "weekly", "remaining": value}])).encode()
        out = BytesIO()
        browser.receive(BytesIO(struct.pack("<I", len(data)) + data), out, tmp_path)
        assert not json.loads(out.getvalue()[4:])["ok"]
    assert browser.load(tmp_path, "gemini")["rows"] == browser.clean(EXAMPLE)["rows"]


def test_legacy_manual_percent_is_not_presented_as_live(settings, app):
    settings.setValue("manual/gemini/remaining", 80)
    settings.setValue("manual/openai/remaining", 88)
    quotas = Quotas(settings)
    assert quotas.read("gemini").remaining is None
    assert quotas.read("openai").remaining is None
    assert quotas.read("openai").title == "Codex"
    quotas.shutdown()
