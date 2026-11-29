import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from common.configuration import ROOT, client_host, resolve
from common.engines import server_command


class ConfigurationTests(unittest.TestCase):
    def test_wildcard_binding_keeps_local_clients_on_loopback(self):
        bundle = resolve("linux", "flash-next-gufo")
        settings = {**bundle["runtime"], "host": "0.0.0.0"}
        command = server_command(Path("gufo"), Path("weights"), bundle["model"], settings)
        self.assertEqual(command[command.index("--host") + 1], "0.0.0.0")
        self.assertEqual(client_host(settings["host"]), "127.0.0.1")
        self.assertEqual(client_host("192.168.1.100"), "192.168.1.100")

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

    def test_linux_default_does_not_select_an_untested_windows_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            path = root / "config/profiles/large-gufo.json"
            linux = json.loads(path.read_text())
            linux["platforms"] = {"linux": linux["platforms"]["linux"]}
            (path.parent / "linux-default.json").write_text(json.dumps(linux))
            (root / "config/defaults.json").write_text(json.dumps({
                "profile": "large-gufo", "linux_profile": "linux-default"}))
            self.assertEqual(resolve("linux", root=root)["profile"], "linux-default")
            self.assertEqual(resolve("windows", root=root)["profile"], "large-gufo")
            self.assertEqual(resolve("linux", "large-gufo", root=root)["profile"], "large-gufo")

    def test_unsupported_engines_and_missing_optional_artifacts_fail_clearly(self):
        with self.assertRaisesRegex(ValueError, "not implemented"):
            server_command(Path("engine"), Path("weights"), {}, {"adapter": "future-engine"})
        bundle = resolve("windows")
        model = {**bundle["model"], "mtp": None}
        with self.assertRaisesRegex(ValueError, "no configured MTP"):
            server_command(Path("engine"), Path("weights"), model, bundle["runtime"])

    def test_named_runtimes_select_binaries_and_pinned_releases(self):
        engine = json.loads((ROOT / "config/engines/gufo.json").read_text())
        for platform, installation in engine["platforms"].items():
            self.assertIn(installation["runtime"], installation["runtimes"])
            for name, item in installation["runtimes"].items():
                self.assertIn(item["release"], engine["releases"], f"{platform}/{name}")
                selected = resolve(platform, "flash-next-gufo", runtime=name)["runtime"]
                self.assertEqual(selected["engine_runtime"], name)
                self.assertEqual(selected["binary"], item["binary"])
                self.assertNotIn("runtimes", selected)
        with self.assertRaisesRegex(ValueError, "Unknown gufo windows runtime"):
            resolve("windows", "flash-next-gufo", runtime="v9.9.9")

    def test_deprecated_tuning_flags_reach_only_legacy_runtimes(self):
        bundle = resolve("windows", "flash-next-gufo")
        settings = {**bundle["runtime"], "mtp": True, "context": 131072}
        for legacy in (True, False):
            command = server_command(Path("gufo"), Path("weights"), bundle["model"], {**settings, "legacy_cli": legacy})
            self.assertEqual("--prefill-chunk" in command, legacy)
            self.assertEqual("--draft-tokens" in command, legacy)
            self.assertIn("--mtp-model", command)

    def test_yarn_is_enabled_only_above_native_context(self):
        bundle = resolve("windows", "flash-next-gufo")
        for context, expected in ((262144, False), (524288, True)):
            command = server_command(Path("gufo"), Path("weights"), bundle["model"],
                                     {**bundle["runtime"], "context": context})
            self.assertEqual("--enable-yarn" in command, expected)

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell.exe"), "Windows resolver parity")
    def test_windows_and_python_resolvers_agree(self):
        engine = json.loads((ROOT / "config/engines/gufo.json").read_text())
        for runtime in [None, *engine["platforms"]["windows"]["runtimes"]]:
            argument = f" -Runtime '{runtime}'" if runtime else ""
            command = f". './windows/Project.ps1' -Profile 'flash-next-gufo'{argument}; $WindowsConfig | ConvertTo-Json -Compress"
            result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command], cwd=ROOT,
                                    text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(result.stdout), resolve("windows", "flash-next-gufo", runtime=runtime)["runtime"])


if __name__ == "__main__":
    unittest.main()
