import importlib.util
import base64
import errno
import io
import json
from pathlib import Path
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dashboard", ROOT / "common/dashboard.py")
dashboard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashboard)


class FakeHost:
    def sample(self):
        return {"cpu_percent": 10, "memory_total": 1000, "memory_available": 500,
                "gpu_percent": None}

    def close(self):
        pass


class DashboardTests(unittest.TestCase):
    def test_repeated_start_reuses_only_matching_dashboard(self):
        state = {"app": dashboard.APP, "profile": "flash-next-gufo",
                 "upstream": "http://127.0.0.1:18080"}
        for existing, matches in ((state, True),
                                  ({**state, "upstream": "http://127.0.0.1:19999"}, False),
                                  ({"app": "another-service"}, False)):
            with self.subTest(existing=existing), \
                    patch.object(dashboard.sys, "argv", ["dashboard.py", "--profile", "flash-next-gufo", "--server-port", "18080", "--open-browser"]), \
                    patch.object(dashboard, "load_host", return_value=FakeHost()), \
                    patch.object(dashboard, "DashboardServer", side_effect=OSError(errno.EADDRINUSE, "Address already in use")), \
                    patch.object(dashboard, "urlopen", return_value=io.BytesIO(json.dumps(existing).encode())), \
                    patch.object(dashboard.webbrowser, "open") as browser, \
                    patch.object(dashboard.sys, "stdout", io.StringIO()), \
                    patch.object(dashboard.sys, "stderr", io.StringIO()):
                if matches:
                    dashboard.main()
                    browser.assert_called_once_with("http://127.0.0.1:18081")
                else:
                    with self.assertRaises(SystemExit) as raised:
                        dashboard.main()
                    self.assertEqual(raised.exception.code, 2)
                    browser.assert_not_called()

    def test_image_messages_are_preserved_and_invalid_images_rejected(self):
        image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nfixture").decode()
        parts = [{"type": "image_url", "image_url": {"url": image}}, {"type": "text", "text": "Describe this image."}]
        payload = dashboard.chat_payload({"messages": [{"role": "user", "content": parts}]}, "Qwen")
        self.assertEqual(payload["messages"][0]["content"][0]["image_url"]["detail"], "low")
        self.assertEqual(payload["messages"][0]["content"][0]["image_url"]["url"], image)
        for url in ("https://example.com/image.png", "data:image/png;base64,aGVsbG8=", "data:image/gif;base64,AAAA"):
            with self.assertRaises(ValueError):
                dashboard.clean_content([{"type": "image_url", "image_url": {"url": url}}], "user")
        with self.assertRaises(ValueError):
            dashboard.clean_content(parts, "assistant")
        with self.assertRaises(ValueError):
            dashboard.clean_content([parts[0]] * 3, "user")

    def test_global_metrics_observe_external_work_and_counter_reset(self):
        monitor = dashboard.Monitor("http://127.0.0.1:1", [], host=FakeHost())
        counts = {"prompt": 100, "generated": 20}

        def get(endpoint, text=False):
            if endpoint == "/props":
                return {"model_alias": "test", "total_slots": 1,
                        "default_generation_settings": {"n_ctx": 32768}}
            if endpoint == "/slots":
                return [{"is_processing": True, "n_prompt_tokens": 100,
                         "next_token": [{"n_decoded": 25}]}]
            return (f"llamacpp:prompt_tokens_total {counts['prompt']}\n"
                    f"llamacpp:tokens_predicted_total {counts['generated']}\n"
                    "llamacpp:requests_processing 1\nllamacpp:predicted_tokens_seconds 30\n")

        monitor.get = get
        monitor.poll()
        self.assertEqual(monitor.snapshot()["decode_live"], 0)
        counts.update(prompt=500, generated=45)
        monitor.poll()
        state = monitor.snapshot()
        self.assertGreater(state["prefill_live"], 0)
        self.assertGreater(state["decode_live"], 0)
        self.assertEqual(state["decode_last"], 30)
        self.assertEqual(state["context_used"], 125)
        self.assertEqual(state["phase"], "decode")
        self.assertIsNone(state["host"]["gpu_percent"])
        counts.update(prompt=0, generated=0)
        monitor.poll()
        self.assertEqual(monitor.snapshot()["decode_live"], 0)

    def test_offline_does_not_fabricate_zero_rates_or_hide_host(self):
        monitor = dashboard.Monitor("http://127.0.0.1:1", [], host=FakeHost())
        monitor.get = lambda *args, **kwargs: (_ for _ in ()).throw(OSError("offline"))
        monitor.poll()
        state = monitor.snapshot()
        self.assertFalse(state["connected"])
        self.assertIsNone(state["decode_live"])
        self.assertEqual(state["host"]["cpu_percent"], 10)

    def test_log_reader_partial_utf16_and_duplicate_records(self):
        line = ("2026-11-07 16:00:00 [INFO] [http] request=r42 event=completed "
                "path=/v1/chat/completions status=200 prompt_tokens=100 generated_tokens=20 "
                "prefill_tps=1200.5 decode_tps=30.1 ttft_ms=80.0 finish=stop\n")
        with tempfile.TemporaryDirectory() as temporary:
            first = Path(temporary) / "first.log"
            second = Path(temporary) / "second.log"
            first.write_bytes(line[:80].encode())
            reader = dashboard.LogReader([first, second])
            self.assertEqual(reader.poll(), [])
            with first.open("ab") as stream:
                stream.write(line[80:].encode())
            records = reader.poll()
            self.assertEqual(records[0]["decode_tps"], 30.1)
            second.write_bytes(line.encode("utf-16"))
            self.assertEqual(reader.poll(), [])

    def test_request_controls_are_bounded_and_model_is_fixed(self):
        body = {"messages": [{"role": "user", "content": "Hello"}],
                "settings": {"thinking": False, "reasoning_effort": "xhigh"}, "model": "other"}
        payload = dashboard.chat_payload(body, "Qwen")
        self.assertEqual(payload["model"], "Qwen")
        self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
        self.assertTrue(payload["stream"])
        for setting in ({"temperature": float("nan")}, {"max_tokens": 999999},
                        {"top_k": 2.5}, {"thinking": "false"}):
            with self.assertRaises(ValueError):
                dashboard.chat_payload({"messages": body["messages"], "settings": setting}, "Qwen")

    def test_http_stream_proxy_and_local_origin_validation(self):
        received = []
        stream = ('data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n'
                  'data: {"timings":{"predicted_per_second":30}}\n\ndata: [DONE]\n\n').encode()

        class Upstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(stream)))
                self.end_headers()
                self.wfile.write(stream)

        with HTTPServer(("127.0.0.1", 0), Upstream) as upstream:
            upstream_thread = threading.Thread(target=upstream.serve_forever, daemon=True)
            upstream_thread.start()
            monitor = dashboard.Monitor(f"http://127.0.0.1:{upstream.server_port}", [], host=FakeHost())
            with dashboard.DashboardServer(("127.0.0.1", 0), monitor, "Qwen") as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                base = f"http://127.0.0.1:{server.server_port}"
                try:
                    payload = json.dumps({"messages": [{"role": "user", "content": "Hello"}]}).encode()
                    request = Request(base + "/api/chat", data=payload, headers={"Content-Type": "application/json"})
                    with urlopen(request) as response:
                        self.assertEqual(response.read(), stream)
                    self.assertEqual(received[0]["model"], "Qwen")
                    monitor.state["model"] = "Another-loaded-model"
                    with urlopen(request) as response:
                        self.assertEqual(response.read(), stream)
                    self.assertEqual(received[-1]["model"], "Another-loaded-model")
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(Request(base + "/api/state", headers={"Origin": "https://unrelated.example"}))
                    self.assertEqual(caught.exception.code, 403)
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(base + "/../../config/windows.json")
                    self.assertEqual(caught.exception.code, 404)
                finally:
                    server.shutdown()
                    thread.join()
            upstream.shutdown()
            upstream_thread.join()


if __name__ == "__main__":
    unittest.main()
