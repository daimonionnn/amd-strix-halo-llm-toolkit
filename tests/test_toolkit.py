import contextlib
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("toolkit", ROOT / "common/toolkit.py")
toolkit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(toolkit)


class ToolkitTests(unittest.TestCase):
    def test_downloads_keep_sidecars_with_their_pinned_repository(self):
        model = {"repository": "publisher/target", "revision": "target-revision",
                 "downloader": "huggingface_hub==2.4.0",
                 "artifact_sources": {"MTP/draft.gguf": {
                     "repository": "publisher/draft", "revision": "draft-revision"}}}
        manifest = [{"path": name} for name in ("weights.gguf", "MTP/draft.gguf", "projector.gguf")]
        directory = Path("models with spaces")
        commands = toolkit.download_commands("uv", model, manifest, directory)
        self.assertEqual(len(commands), 2)
        self.assertEqual(commands[0][9:], ["publisher/target", "weights.gguf", "projector.gguf",
                                         "--revision", "target-revision", "--local-dir", str(directory)])
        self.assertEqual(commands[1][9:], ["publisher/draft", "MTP/draft.gguf", "--revision",
                                         "draft-revision", "--local-dir", str(directory)])
        model.pop("artifact_sources")
        self.assertEqual(len(toolkit.download_commands("uv", model, manifest, directory)), 1)

    def test_detects_same_size_corruption(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "weights.gguf"
            original = b"original"
            path.write_bytes(b"modified")
            manifest = [{"path": path.name, "size": len(original),
                         "sha256": hashlib.sha256(original).hexdigest()}]
            with contextlib.redirect_stdout(io.StringIO()):
                toolkit.verify_files(temporary, manifest)
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                toolkit.verify_files(temporary, manifest, sha256=True)

    def test_missing_and_truncated_models_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = [{"path": "missing.gguf", "size": 100, "sha256": "unused"}]
            with self.assertRaisesRegex(ValueError, "Missing"):
                toolkit.verify_files(temporary, manifest)
            (Path(temporary) / "missing.gguf").write_bytes(b"short")
            with self.assertRaisesRegex(ValueError, "Incorrect size"):
                toolkit.verify_files(temporary, manifest)

    def test_linux_launch_preserves_paths_and_mtp_selection(self):
        model, profile = toolkit.configuration("linux")
        path = Path("models with spaces")
        command = toolkit.server_command(Path("gufo with spaces"), path, model, profile)
        self.assertEqual(command[command.index("--model") + 1], str(path / model["target"]))
        self.assertEqual(command[command.index("--speculative") + 1], "mtp")
        self.assertEqual(command[command.index("--mmproj") + 1], str(path / model["vision"]))
        self.assertEqual(command[command.index("--mtp-model") + 1], str(path / model["mtp"]))
        profile["mtp"] = False
        command = toolkit.server_command(Path("gufo"), path, model, profile)
        self.assertEqual(command[command.index("--speculative") + 1], "off")
        self.assertNotIn("--mtp-model", command)

    def test_pinned_manifest_matches_launch_and_download_artifacts(self):
        model, _ = toolkit.configuration("windows", "flash-next-gufo")
        manifest = toolkit.read_json(ROOT / model["manifest"])
        paths = [entry["path"] for entry in manifest]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertIn(model["target"], paths)
        self.assertIn(model["mtp"], paths)
        self.assertIn(model["vision"], paths)
        self.assertEqual(sum(entry["size"] for entry in manifest), 115028765978)

    def test_api_smoke_validates_server_identity_and_nonempty_answer(self):
        model_id = "Qwen3.8-Flash-Next"
        state = {"answer": "Hello", "model": model_id}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def reply(self, value):
                body = json.dumps(value).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.reply({"status": "ready", "model": state["model"]} if self.path == "/ready"
                           else {"data": [{"id": state["model"]}]})

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                state["thinking"] = payload["chat_template_kwargs"]["enable_thinking"]
                self.reply({"model": state["model"], "choices": [{"message": {"content": state["answer"]}}]})

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}"
            try:
                result = toolkit.smoke_test(url, model_id)
                self.assertEqual(result["response"]["choices"][0]["message"]["content"], "Hello")
                self.assertFalse(state["thinking"])
                state["answer"] = " "
                with self.assertRaisesRegex(ValueError, "no text"):
                    toolkit.smoke_test(url, model_id)
                state["model"] = "another-model"
                with self.assertRaisesRegex(ValueError, "readiness"):
                    toolkit.smoke_test(url, model_id)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
