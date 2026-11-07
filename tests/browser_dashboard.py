"""Optional real-browser integration check against the running local services.

uv run --no-project --python 3.12 --with playwright python tests/browser_dashboard.py
Uses an already installed Chrome/Edge. Creates screenshots under logs/windows/.
"""
import json
import os
from pathlib import Path
import threading
import time
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "logs" / ("windows" if os.name == "nt" else "linux")
OUTPUT.mkdir(parents=True, exist_ok=True)
browsers = [os.environ.get("DASHBOARD_BROWSER", ""),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            "/usr/bin/chromium", "/usr/bin/google-chrome"]
binary = next((path for path in browsers if path and Path(path).is_file()), None)
if not binary:
    raise SystemExit("Set DASHBOARD_BROWSER to an installed Chromium browser.")

external_result = {}


def external_request():
    body = {"model": "Qwen3.8-Flash-Next", "messages": [{"role": "user", "content":
            "Explain how token generation works in a language model. Write at least twenty sentences in English."}],
            "max_tokens": 160, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}}
    try:
        request = Request("http://127.0.0.1:18080/v1/chat/completions",
                          data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=90) as response:
            external_result["response"] = json.load(response)
    except Exception as error:
        external_result["error"] = str(error)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=binary, headless=True, args=["--disable-gpu"])
    page = browser.new_page(viewport={"width": 1600, "height": 1080}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

    def wait_state(expression, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = page.evaluate(expression)
            if value:
                return value
            page.wait_for_timeout(150)
        raise AssertionError(f"Timed out waiting for: {expression}")

    page.goto("http://127.0.0.1:18081/", wait_until="networkidle")
    wait_state("document.getElementById('connection').textContent.includes('online')")
    page.screenshot(path=str(OUTPUT / "dashboard-overview.png"), full_page=True)
    page.locator("#settings-button").click()
    page.locator('input[name="max_tokens"]').fill("128")
    page.locator('input[name="temperature"]').fill("0")
    page.locator('#settings-form button[type="submit"]').click()
    page.locator("#prompt").fill("In one short English sentence, explain what Strix Halo is.")
    page.locator("#send-button").click()
    page.locator("#stop-button").wait_for(state="hidden", timeout=90000)
    answer = page.locator(".message.assistant .message-body").last.inner_text()
    assert answer.strip(), "Chat returned no text"
    assert "TG" in page.locator(".message.assistant .message-meta").last.inner_text(), "No streamed timings"
    assert page.locator("#chat-error").is_hidden(), "Chat displayed an error"
    chat_count = page.locator(".message").count()
    worker = threading.Thread(target=external_request)
    worker.start()
    wait_state("latestState.processing > 0 && latestState.decode_live > 0", timeout=45)
    active = page.evaluate("({phase:latestState.phase,decode:latestState.decode_live,context:latestState.context_used,gpu:latestState.host.gpu_percent})")
    assert active["context"] > 0
    page.screenshot(path=str(OUTPUT / "dashboard-external-request.png"), full_page=True)
    deadline = time.monotonic() + 90
    while worker.is_alive() and time.monotonic() < deadline:
        page.wait_for_timeout(300)
    worker.join(timeout=1)
    assert not worker.is_alive(), "External request did not complete"
    assert "error" not in external_result, external_result
    assert external_result["response"]["choices"][0]["message"]["content"].strip()
    generated = external_result["response"]["usage"]["completion_tokens"]
    wait_state(f"latestState.requests[0]?.generated_tokens === {generated} && latestState.processing === 0", timeout=15)
    assert page.locator(".message").count() == chat_count, "External requests changed the GUI conversation"
    page.screenshot(path=str(OUTPUT / "dashboard-chat.png"), full_page=True)
    # Abort a GUI stream and verify the upstream stops as well.
    page.locator("#prompt").fill("Write at least one hundred sentences in English about computer memory.")
    page.locator("#send-button").click()
    wait_state("document.querySelector('.message.assistant.pending .message-body')?.textContent.length > 20")
    page.locator("#stop-button").click()
    page.locator("#stop-button").wait_for(state="hidden", timeout=15000)
    assert "stopped" in page.locator("#chat-error").inner_text()
    assert page.locator(".message.assistant").count() == 2, "Cancelled stream lost its partial answer"
    wait_state("latestState.processing === 0 && latestState.requests[0]?.finish === 'cancelled'", timeout=15)
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(500)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile horizontal overflow"
    page.screenshot(path=str(OUTPUT / "dashboard-mobile.png"), full_page=True)
    assert not errors, errors
    (OUTPUT / "dashboard-browser-test.json").write_text(json.dumps({
        "chat_answer": answer, "external_live": active, "external_completion_tokens":
        external_result["response"]["usage"]["completion_tokens"], "browser_errors": errors,
        "mobile_no_overflow": True, "cancellation_stopped_upstream": True}, ensure_ascii=False, indent=2), encoding="utf-8")
    browser.close()
print("PASS: browser chat, streaming timings, external Gufo request, live telemetry and mobile layout.")
