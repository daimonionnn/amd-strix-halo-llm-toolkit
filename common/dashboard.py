"""Local chat and global Gufo monitoring. Python standard library only."""
import argparse
import base64
import binascii
import errno
from collections import deque
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.configuration import client_host, resolve
APP = "strix-halo-dashboard"
MAX_CHAT_BYTES = 8 * 1024 * 1024
MAX_IMAGE_BYTES = 4 * 1024 * 1024


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def parse_metrics(text):
    values = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        match = re.match(r"([^\s{]+)(?:\{[^}]*\})?\s+([-+\d.eE]+)", line)
        if match:
            value = float(match[2])
            if math.isfinite(value):
                values[match[1]] = value
    return values


def parse_request(line):
    if "event=completed" not in line or "prefill_tps=" not in line:
        return None
    timestamp = re.search(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}", line)
    if not timestamp:
        return None
    fields = dict(re.findall(r"(\w+)=(\S+)", line))
    result = {"id": fields.get("request", "?"), "time": timestamp[0].replace("T", " "),
              "path": fields.get("path", ""), "finish": fields.get("finish", ""),
              "status": fields.get("status", ""), "cache": fields.get("cache", "")}
    for key in ("prompt_tokens", "generated_tokens", "prefill_tps", "decode_tps", "ttft_ms",
                "cached_tokens", "duration_ms", "draft_accepted", "draft_proposed"):
        try:
            result[key] = float(fields[key])
        except (KeyError, ValueError):
            result[key] = None
    return result


class LogReader:
    def __init__(self, paths):
        self.paths = paths
        self.offsets = {}
        self.partial = {}
        self.seen = deque(maxlen=512)

    def poll(self):
        records = []
        for path in self.paths:
            try:
                size = path.stat().st_size
                offset = self.offsets.get(path, max(0, size - 128 * 1024))
                if size < offset:
                    offset = 0
                    self.partial[path] = b""
                with path.open("rb") as stream:
                    stream.seek(offset)
                    chunk = stream.read(1024 * 1024)
                    self.offsets[path] = stream.tell()
                data = self.partial.get(path, b"") + chunk
                lines = data.split(b"\n")
                self.partial[path] = lines.pop()
                for line in lines:
                    # PowerShell redirection can produce UTF-16 logs.
                    record = parse_request(line.replace(b"\x00", b"").decode("utf-8", "replace"))
                    if record:
                        key = (record["time"], record["id"], record["path"])
                        if key not in self.seen:
                            self.seen.append(key)
                            records.append(record)
            except OSError:
                continue
        return sorted(records, key=lambda item: item["time"])


def load_host():
    platform = "windows" if os.name == "nt" else "linux"
    spec = importlib.util.spec_from_file_location("host_telemetry", ROOT / platform / "telemetry.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.HostTelemetry()


class Monitor:
    def __init__(self, upstream, logs, interval=1.0, host=None, metadata=None):
        self.upstream = upstream.rstrip("/")
        self.interval = interval
        self.host = host or load_host()
        self.logs = LogReader(logs)
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.history = deque(maxlen=180)
        self.requests = deque(maxlen=30)
        self.previous = None
        self.props = {}
        self.props_at = 0
        self.metadata = metadata or {}
        self.state = {**self.metadata, "app": APP, "connected": False, "error": "Connecting to inference server…",
                      "history": [], "requests": [], "host": {}}

    def get(self, endpoint, text=False):
        with urlopen(self.upstream + endpoint, timeout=2) as response:
            data = response.read().decode("utf-8")
            return data if text else json.loads(data)

    def poll(self):
        stamp = time.time()
        host_error = None
        try:
            hardware = self.host.sample()
        except Exception as error:
            hardware, host_error = {}, str(error)
        state = {**self.metadata, "app": APP, "timestamp": stamp, "upstream": self.upstream,
                 "host": hardware, "host_error": host_error}
        try:
            metrics = parse_metrics(self.get("/metrics", text=True))
            slots = self.get("/slots")
            if stamp - self.props_at > 15:
                self.props = self.get("/props")
                self.props_at = stamp
            prompt_total = metrics.get("llamacpp:prompt_tokens_total", 0)
            generated_total = metrics.get("llamacpp:tokens_predicted_total", 0)
            prefill, decode = 0.0, 0.0
            if self.previous:
                elapsed = max(0.01, time.monotonic() - self.previous[0])
                # A Gufo restart resets counters: never turn it into a negative rate.
                prefill = max(0, prompt_total - self.previous[1]) / elapsed
                decode = max(0, generated_total - self.previous[2]) / elapsed
            self.previous = (time.monotonic(), prompt_total, generated_total)
            active = [slot for slot in slots if slot.get("is_processing")]
            used = sum(slot.get("n_prompt_tokens", 0) +
                       sum(item.get("n_decoded", 0) for item in slot.get("next_token", []))
                       for slot in active)
            phase = "idle"
            if active:
                phase = "decode" if any(any(item.get("n_decoded", 0) for item in
                    slot.get("next_token", [])) for slot in active) else "prefill"
            settings = self.props.get("default_generation_settings", {})
            state.update(connected=True, error=None, metrics=metrics, slots=slots,
                         model=self.props.get("model_alias", self.props.get("model")),
                         build=self.props.get("build_info"), context=settings.get("n_ctx"),
                         server_defaults=settings.get("params", {}),
                         vision=self.props.get("modalities", {}).get("vision", False),
                         sessions=self.props.get("total_slots"), context_used=used,
                         phase=phase, prefill_live=prefill, decode_live=decode,
                         prefill_last=metrics.get("llamacpp:prompt_tokens_seconds"),
                         decode_last=metrics.get("llamacpp:predicted_tokens_seconds"),
                         processing=metrics.get("llamacpp:requests_processing", 0),
                         queued=metrics.get("llamacpp:requests_deferred", 0))
        except (OSError, ValueError, TypeError) as error:
            self.previous = None
            self.props_at = 0
            state.update(connected=False, error=str(error), phase="offline",
                         prefill_live=None, decode_live=None)
        for request in self.logs.poll():
            self.requests.append(request)
        self.history.append({"time": stamp, "prefill": state.get("prefill_live"),
                             "decode": state.get("decode_live"), "cpu": hardware.get("cpu_percent"),
                             "gpu": hardware.get("gpu_percent")})
        state["history"] = list(self.history)
        state["requests"] = list(reversed(self.requests))
        with self.lock:
            self.state = state

    def run(self):
        while not self.stop.is_set():
            started = time.monotonic()
            self.poll()
            self.stop.wait(max(0.05, self.interval - (time.monotonic() - started)))
        self.host.close()

    def snapshot(self):
        with self.lock:
            return self.state


def clean_content(content, role):
    if isinstance(content, str):
        return content
    if role != "user" or not isinstance(content, list) or not 1 <= len(content) <= 8:
        raise ValueError("Message content must be text or a user image/text parts list.")
    parts = []
    images = 0
    for part in content:
        if not isinstance(part, dict):
            raise ValueError("Invalid message content part.")
        if part.get("type") == "text" and isinstance(part.get("text"), str):
            parts.append({"type": "text", "text": part["text"]})
        elif part.get("type") == "image_url" and isinstance(part.get("image_url"), dict):
            url = part["image_url"].get("url", "")
            if not isinstance(url, str):
                raise ValueError("Invalid image URL.")
            match = re.fullmatch(r"data:image/(png|jpeg);base64,([A-Za-z0-9+/=]+)", url)
            if not match or len(match[2]) > (MAX_IMAGE_BYTES + 2) // 3 * 4:
                raise ValueError("Use a PNG or JPEG image no larger than 4 MiB.")
            try:
                image = base64.b64decode(match[2], validate=True)
            except (binascii.Error, ValueError):
                raise ValueError("Invalid base64 image.") from None
            if len(image) > MAX_IMAGE_BYTES or not (
                (match[1] == "png" and image.startswith(b"\x89PNG\r\n\x1a\n")) or
                (match[1] == "jpeg" and image.startswith(b"\xff\xd8\xff"))):
                raise ValueError("Image contents do not match the selected PNG/JPEG format.")
            detail = part["image_url"].get("detail", "low")
            if detail not in ("low", "auto", "high"):
                raise ValueError("Invalid image detail level.")
            images += 1
            if images > 2:
                raise ValueError("Attach no more than two images per message.")
            parts.append({"type": "image_url", "image_url": {"url": url, "detail": detail}})
        else:
            raise ValueError("Unsupported message content part.")
    return parts


def chat_payload(body, model):
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages or len(messages) > 200:
        raise ValueError("Chat must contain between 1 and 200 messages.")
    clean = []
    for message in messages:
        if not isinstance(message, dict) or message.get("role") not in ("system", "user", "assistant"):
            raise ValueError("Invalid message role.")
        item = {"role": message["role"], "content": clean_content(message.get("content"), message["role"])}
        if item["role"] == "assistant" and isinstance(message.get("reasoning_content"), str):
            item["reasoning_content"] = message["reasoning_content"]
        clean.append(item)
    settings = body.get("settings", {})
    if not isinstance(settings, dict):
        raise ValueError("Invalid settings.")
    payload = {"model": model, "messages": clean, "stream": True,
               "stream_options": {"include_usage": True}, "return_progress": True}
    for key, default, minimum, maximum, integer in (
        ("temperature", 0.7, 0, 2, False), ("top_p", 0.8, 0, 1, False),
        ("top_k", 20, 0, 500, True), ("max_tokens", 2048, 1, 32768, True)):
        value = settings.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"Invalid value for {key}.")
        if not minimum <= value <= maximum or (integer and int(value) != value):
            raise ValueError(f"{key} must be between {minimum} and {maximum}.")
        payload[key] = int(value) if integer else value
    thinking = settings.get("thinking", False)
    if not isinstance(thinking, bool):
        raise ValueError("Invalid thinking mode.")
    payload["chat_template_kwargs"] = {"enable_thinking": thinking}
    if thinking:
        effort = settings.get("reasoning_effort", "high")
        if effort not in ("low", "medium", "high", "xhigh"):
            raise ValueError("Invalid reasoning effort.")
        payload["chat_template_kwargs"]["reasoning_effort"] = effort
    return payload


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, monitor, model):
        self.monitor, self.model = monitor, model
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def json_response(self, status, value):
        self.reply(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json")

    def reply(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def local_request(self):
        allowed = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        if self.headers.get("Host") not in allowed:
            self.json_response(403, {"error": "Use the local dashboard address."})
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in {"http://" + host for host in allowed}:
            self.json_response(403, {"error": "Cross-origin requests are not allowed."})
            return False
        return True

    def do_GET(self):
        if not self.local_request():
            return
        path = urlparse(self.path).path
        if path == "/api/state":
            self.json_response(200, self.server.monitor.snapshot())
            return
        assets = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "application/javascript"),
                  "/style.css": ("style.css", "text/css")}
        if path in assets:
            name, content_type = assets[path]
            self.reply(200, (ROOT / "gui" / name).read_bytes(), content_type)
        elif path == "/favicon.ico":
            self.reply(204, b"", "image/x-icon")
        else:
            self.json_response(404, {"error": "Not found."})

    def do_POST(self):
        if not self.local_request():
            return
        if self.path != "/api/chat":
            self.json_response(404, {"error": "Not found."})
            return
        upstream = None
        try:
            if self.headers.get_content_type() != "application/json":
                self.json_response(415, {"error": "JSON is required."})
                return
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_CHAT_BYTES:
                raise ValueError("Request must fit within 8 MiB, including image history.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Invalid request.")
            model = self.server.monitor.snapshot().get("model") or self.server.model
            payload = chat_payload(body, model)
            request = Request(self.server.monitor.upstream + "/v1/chat/completions",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"})
            upstream = urlopen(request, timeout=900)
        except HTTPError as error:
            self.json_response(error.code, {"error": error.read(8192).decode("utf-8", "replace")})
            return
        except (OSError, ValueError, TypeError) as error:
            self.json_response(502 if isinstance(error, OSError) else 400, {"error": str(error)})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            while line := upstream.readline():
                self.wfile.write(line)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            upstream.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18081)
    parser.add_argument("--server-port", "--gufo-port", dest="server_port", type=int)
    parser.add_argument("--profile")
    parser.add_argument("--log-file", type=Path, action="append", default=[])
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or (args.server_port is not None and not 1 <= args.server_port <= 65535):
        parser.error("port must be between 1 and 65535")
    platform = "windows" if os.name == "nt" else "linux"
    bundle = resolve(platform, args.profile)
    profile, model = bundle["runtime"], bundle["model"]
    if profile["adapter"] != "gufo":
        parser.error(f"Dashboard telemetry adapter '{profile['adapter']}' is not implemented")
    upstream = f"http://{client_host(profile['host'])}:{args.server_port or profile['port']}"
    legacy_logs = ([ROOT / "logs/gufo-32k-ar.log", ROOT / "logs/windows/gufo.log",
                     ROOT / "logs/windows/gufo.stderr.log"] if platform == "windows"
                    else [ROOT / "logs/linux/gufo.log"])
    default_logs = [ROOT / profile["log_file"]]
    if bundle["profile"] == "flash-next-gufo":
        default_logs += legacy_logs
    log_paths = args.log_file or default_logs
    metadata = {"profile": bundle["profile"],
                "engine": {"id": profile["engine"], "name": profile["engine_name"]},
                "model_config": {key: model.get(key) for key in ("id", "name", "quantization")}}
    monitor = Monitor(upstream, log_paths, metadata=metadata)
    url = f"http://127.0.0.1:{args.port}"
    try:
        server = DashboardServer(("127.0.0.1", args.port), monitor, model["id"])
    except OSError as error:
        monitor.host.close()
        if error.errno not in (errno.EADDRINUSE, 10048):
            raise
        try:
            with urlopen(url + "/api/state", timeout=2) as response:
                existing = json.loads(response.read(1024 * 1024))
            matches = (isinstance(existing, dict) and existing.get("app") == APP
                       and existing.get("profile") == bundle["profile"]
                       and existing.get("upstream") == upstream)
        except (OSError, ValueError):
            matches = False
        if not matches or args.log_file:
            parser.exit(2, f"Port {args.port} is already in use. Open {url} or select another --port.\n")
        print(f"Dashboard already running: {url} | {profile['engine_name']} [{bundle['profile']}]: {upstream}", flush=True)
        if args.open_browser:
            webbrowser.open(url)
        return
    thread = threading.Thread(target=monitor.run, daemon=True)
    thread.start()
    print(f"Strix Halo dashboard: {url} | {profile['engine_name']} [{bundle['profile']}]: {upstream}", flush=True)
    if args.open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        monitor.stop.set()
        thread.join(timeout=8)


if __name__ == "__main__":
    main()
