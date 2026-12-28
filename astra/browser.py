"""Chrome native messaging host and Windows per-user registration. No HTTP listener."""

import json
import os
import re
import struct
import sys
import tempfile
import time
from pathlib import Path

HOST = "org.gptdeskpet.astra"
ORIGIN = "chrome-extension://onicafikamiphjoiflbcijaljclbdpma/"
REGISTRY = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST}"
WINDOWS = {"current": "目前用量", "weekly": "每週上限", "fiveHour": "5 小時上限"}
PRODUCTS = {"chatgpt": "ChatGPT", "codex": "Codex", "gemini": "Gemini"}
PLANS = ("", "Free", "Go", "Plus", "Pro", "Ultra", "Business", "Enterprise", "Team")
MAX_SIZE = 2048


def data_dir():
    return Path(os.environ["LOCALAPPDATA"]) / "GPT-DESKPET" / "Astra"


def clean(packet):
    """Rebuild the packet using only known labels, ratios, times and optional points."""
    if not isinstance(packet, dict):
        raise TypeError
    product, rows = packet.get("product"), packet.get("rows")
    if product not in PRODUCTS or not isinstance(rows, list) or not 1 <= len(rows) <= 3:
        raise ValueError
    plan = packet.get("plan", "")
    if plan not in PLANS:
        raise ValueError
    points = packet.get("points", "")
    if not isinstance(points, str) or not re.fullmatch(r"(?:[0-9]{1,10}(?:\.[0-9]{1,3})?)?", points):
        raise ValueError
    result = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError
        kind, value, reset = row.get("kind"), row.get("remaining"), row.get("reset", 0)
        if kind not in WINDOWS or kind in seen:
            raise ValueError
        if type(value) not in (int, float) or not 0 <= value <= 100:
            raise ValueError
        if type(reset) is not int or not 0 <= reset <= 32_503_680_000:
            raise ValueError
        result.append({"kind": kind, "remaining": round(value, 2), "reset": reset})
        seen.add(kind)
    return {"product": product, "plan": plan, "points": points, "rows": result}


def store(packet, folder):
    packet = clean(packet)
    packet["at"] = int(time.time())
    key = packet["product"]
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as out:
        temp = Path(out.name)
        out.write(json.dumps(packet).encode())
    try:
        temp.replace(folder / f"chrome-{key}.json")
    finally:
        temp.unlink(missing_ok=True)


def load(folder, key):
    """Keep each product separate. The 0.7 file is a read-only migration source."""
    if key == "openai":
        choices = (load(folder, "chatgpt"), load(folder, "codex"))
        return max((p for p in choices if p), key=lambda p: p["at"], default=None)
    if key not in PRODUCTS:
        return None
    packets = [_read(folder, key)]
    if key != "gemini":
        packets.append(_read(folder, "openai"))
    return max((p for p in packets if p and p["product"] == key),
               key=lambda p: p["at"], default=None)


def _read(folder, key):
    try:
        with (folder / f"chrome-{key}.json").open("rb") as stream:
            raw = json.loads(stream.read(MAX_SIZE))
        packet = clean(raw)
        at = raw.get("at")
        if type(at) is int and 0 < at <= time.time() + 60:
            return dict(packet, at=at)
    except (OSError, ValueError, TypeError, RecursionError):
        pass
    return None


def receive(stream, output, folder):
    """One bounded JSON message per sendNativeMessage invocation."""
    ok = False
    try:
        size = struct.unpack("<I", stream.read(4))[0]
        if 0 < size <= MAX_SIZE:
            data = stream.read(size)
            if len(data) == size:
                store(json.loads(data), folder)
                ok = True
    except (OSError, ValueError, TypeError, struct.error, RecursionError):
        pass
    reply = json.dumps({"ok": ok}).encode()
    output.write(struct.pack("<I", len(reply)) + reply)
    output.flush()


def registered(folder):
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY) as reg:
            return winreg.QueryValueEx(reg, "")[0] == str(folder / "chrome-host.json")
    except OSError:
        return False


def install(folder):
    """Called only by the Windows app after opting in to Chrome integration."""
    if sys.platform != "win32":
        raise OSError("Windows only")
    import winreg

    root = Path(sys.executable).parent
    host = root / "_internal" / "bridge" / "AstraBridge.exe"
    if not host.is_file() or not (root / "Chrome" / "manifest.json").is_file():
        raise FileNotFoundError
    extension = folder / "Chrome"
    extension.mkdir(parents=True, exist_ok=True)
    for src in (root / "Chrome").iterdir():
        if src.suffix in (".json", ".html", ".js", ".css"):
            target = extension / src.name
            content = src.read_bytes()
            if not target.exists() or target.read_bytes() != content:
                target.write_bytes(content)
    manifest = folder / "chrome-host.json"
    spec = {
        "name": HOST,
        "description": "Astra desktop usage display",
        "path": str(host),
        "type": "stdio",
        "allowed_origins": [ORIGIN],
    }
    manifest.write_text(json.dumps(spec), encoding="utf-8")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRY) as reg:
        winreg.SetValueEx(reg, "", 0, winreg.REG_SZ, str(manifest))
    return extension


def uninstall(folder):
    if registered(folder):
        import winreg

        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REGISTRY)
    for name in ("chrome-host.json", "chrome-openai.json", "chrome-chatgpt.json", "chrome-codex.json", "chrome-gemini.json"):
        (folder / name).unlink(missing_ok=True)


if __name__ == "__main__":
    if sys.argv[1:2] != [ORIGIN]:
        sys.exit(1)
    if sys.platform == "win32":
        import msvcrt

        for pipe in (sys.stdin, sys.stdout):
            msvcrt.setmode(pipe.fileno(), os.O_BINARY)
    receive(sys.stdin.buffer, sys.stdout.buffer, data_dir())
