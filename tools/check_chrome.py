"""Run only on a disposable Windows CI machine, with synthetic documents and no live accounts."""

import os
import sys
import time
import traceback
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from astra import browser

GEMINI = "https://gemini.google.com/usage"
CHAT = "https://gemini.google.com/app/demo"
CODEX = "https://chatgpt.com/codex/settings/usage"
CHATGPT = "https://chatgpt.com/"
PAGES = {
    CHATGPT: """<main><div role="menu"><div>使用額度來源：你的 Pro 方案</div>
        <section>每週上限 剩餘 74%</section></div></main>""",
    CHAT: """<main><div class="conversation-container"><div class="markdown"><h2>用量限制</h2>
          <section class="usage-container">每週上限 已使用 96%</section></div></div></main>""",
    GEMINI: """<main><div><h1>用量限制</h1><span>PRO</span><p>剛才更新</p></div>
      <div class="usage-container"><section><div>目前用量<span aria-hidden="true"></span></div>
      <strong>已使用 0%</strong><div>重設時間：下午5:02</div></section>
      <section><div>每週上限</div><div>重設時間：12月30日上午5:02</div>
      <strong id="val">已使用 31%</strong></section></div>
      <section>訂閱 AI Ultra 即享 5 倍用量</section></main>""",
    CODEX: """<main><div role="menu"><div>使用額度來源：你的 Pro 方案</div>
        <section>每週上限<span>剩餘 93%</span></section>
        <section>點數<span>123 點數</span></section><div>管理用量</div></div></main>""",
}


def local_document(route):
    content = PAGES.get(route.request.url)
    if content:
        route.fulfill(content_type="text/html; charset=utf-8", body=content)
    else:
        route.abort()


def wait_for_reading(page, folder, key, expected):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        data = browser.load(folder, key)
        if data and data["rows"][-1]["remaining"] == expected:
            return data
        page.wait_for_timeout(180)
    raise AssertionError(f"No native reading for {key} with {expected}% remaining")


def check(context, folder):
    context.route("**/*", local_document)
    page = context.new_page()
    page.goto(CHAT)
    page.wait_for_timeout(1300)
    workers = context.service_workers
    worker = workers[0] if workers else context.wait_for_event("serviceworker", timeout=10000)
    assert worker.url == browser.ORIGIN + "background.js"
    assert not browser.load(folder, "gemini")
    page.goto(GEMINI)
    first = wait_for_reading(page, folder, "gemini", 69)
    assert first["plan"] == "Pro"
    assert first["rows"][0]["remaining"] == 100
    assert all(x["reset"] for x in first["rows"])
    page.locator("#val").evaluate("el => el.textContent = '已使用 55%'")
    wait_for_reading(page, folder, "gemini", 45)
    page.goto(CODEX)
    codex = wait_for_reading(page, folder, "codex", 93)
    assert codex["points"] == "123"
    page.goto(CHATGPT)
    wait_for_reading(page, folder, "chatgpt", 74)
    assert browser.load(folder, "codex")["rows"][0]["remaining"] == 93
    print("Chromium extension, update, scope and native messaging passed")


def main():
    if sys.platform != "win32" or os.getenv("GITHUB_ACTIONS") != "true":
        raise SystemExit("Requires an isolated Windows Actions runner")
    folder = browser.data_dir()
    if browser.registered(folder):
        raise SystemExit("Expected a clean test profile")
    exe = Path("dist/Astra/Astra.exe").resolve()
    with patch.object(sys, "executable", str(exe)):
        ext = browser.install(folder)
    try:
        with TemporaryDirectory() as profile, sync_playwright() as pw:
            context = pw.chromium.launch_persistent_context(
                profile,
                channel="chromium",
                headless=True,
                args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}"],
            )
            try:
                check(context, folder)
            finally:
                context.close()
    finally:
        browser.uninstall(folder)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        trace = traceback.extract_tb(error.__traceback__)
        frames = [f"{f.name}:{f.lineno}" for f in trace if f.filename.endswith("check_chrome.py")]
        # Keep failures visible from the job summary without logging URLs or environment details.
        print(f"::error::Browser check failed at {' > '.join(frames)} ({type(error).__name__})")
        raise
