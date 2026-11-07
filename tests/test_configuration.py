import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from common.configuration import ROOT, resolve
from common.engines import server_command


class ConfigurationTests(unittest.TestCase):
    def fixture(self, root):
        files = {
            "defaults.json": {"profile": "large-gufo"},
            "models/large.json": {"id": "Large", "target": "large.gguf", "mtp": "draft.gguf", "vision": "vision.gguf"},
            "models/small.json": {"id": "Small", "target": "small.gguf"},
            "engines/gufo.json": {"id": "gufo", "name": "Gufo", "adapter": "gufo", "platforms": {
                "windows": {"binary": "runtime/windows/gufo.exe"}, "linux": {"binary": "runtime/linux/gufo"}}},
            "profiles/large-gufo.json": {"model": "large", "engine": "gufo", "settings": {
                "host": "127.0.0.1", "port": 18080, "sessions": 1, "context": 32768,
                "prefill_chunk": 4096, "cache_ram_bytes": 2147483648, "mtp": False, "vision": True, "draft_tokens": 7},
                "platforms": {"windows": {"context": 131072, "mtp": True, "model_directory": "D:/Models/Large"},
                              "linux": {"model_directory": "~/models/Large"}}},
        }
        small = json.loads(json.dumps(files["profiles/large-gufo.json"]))
        small["model"] = "small"
        small["settings"].update(mtp=False, vision=False)
        small["platforms"] = {"windows": {"model_directory": "C:/Small"}}
        files["profiles/small-gufo.json"] = small
        for name, value in files.items():
            path = root / "config" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))

    def test_two_models_resolve_independently_with_platform_overrides(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            windows = resolve("windows", root=root)
            linux = resolve("linux", root=root)
            small = resolve("windows", "small-gufo", root=root)
            self.assertEqual(windows["runtime"]["context"], 131072)
            self.assertTrue(windows["runtime"]["mtp"])
            self.assertEqual(linux["runtime"]["context"], 32768)
            self.assertFalse(linux["runtime"]["mtp"])
            self.assertEqual(small["model"]["id"], "Small")
            command = server_command(Path("engine with spaces"), Path("weights with spaces"), small["model"], small["runtime"])
            self.assertNotIn("--mmproj", command)
            self.assertNotIn("--mtp-model", command)
            self.assertEqual(command[command.index("--model") + 1], str(Path("weights with spaces/small.gguf")))
            self.assertNotEqual(windows["runtime"]["log_file"], small["runtime"]["log_file"])
            with self.assertRaisesRegex(ValueError, "no linux configuration"):
                resolve("linux", "small-gufo", root=root)

    def test_unknown_profiles_and_unsafe_keys_fail_before_launch(self):
        for name in ("../outside", "C:/outside", "missing", "UPPERCASE"):
            with self.assertRaises(ValueError):
                resolve("windows", name)

    def test_unsupported_engines_and_missing_optional_artifacts_fail_clearly(self):
        with self.assertRaisesRegex(ValueError, "not implemented"):
            server_command(Path("engine"), Path("weights"), {}, {"adapter": "future-engine"})
        bundle = resolve("windows")
        model = {**bundle["model"], "mtp": None}
        with self.assertRaisesRegex(ValueError, "no configured MTP"):
            server_command(Path("engine"), Path("weights"), model, bundle["runtime"])

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell.exe"), "Windows resolver parity")
    def test_windows_and_python_resolvers_agree(self):
        command = ". './windows/Project.ps1' -Profile 'flash-next-gufo'; $WindowsConfig | ConvertTo-Json -Compress"
        result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command], cwd=ROOT,
                                text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), resolve("windows", "flash-next-gufo")["runtime"])


if __name__ == "__main__":
    unittest.main()
