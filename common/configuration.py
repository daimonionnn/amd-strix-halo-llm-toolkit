"""Resolve a named model/engine profile for the selected operating system."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def default_profile(platform, root=ROOT):
    defaults = read_json(Path(root) / "config/defaults.json")
    return defaults.get("linux_profile", defaults["profile"]) if platform == "linux" else defaults["profile"]


def client_host(host):
    """Connect locally when the server listens on all IPv4 interfaces."""
    return "127.0.0.1" if host == "0.0.0.0" else host


def registry_item(root, group, name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", name):
        raise ValueError(f"Invalid {group} key: {name!r}")
    path = root / "config" / group / f"{name}.json"
    if not path.is_file():
        raise ValueError(f"Unknown {group} key: {name}")
    return read_json(path)


def resolve(platform, profile=None, root=ROOT):
    root = Path(root)
    if platform not in ("windows", "linux"):
        raise ValueError(f"Unsupported platform: {platform}")
    selected = profile or default_profile(platform, root)
    definition = registry_item(root, "profiles", selected)
    model = registry_item(root, "models", definition["model"])
    engine = registry_item(root, "engines", definition["engine"])
    if platform not in definition.get("platforms", {}) or platform not in engine.get("platforms", {}):
        raise ValueError(f"Profile {selected} has no {platform} configuration")
    runtime = {**definition.get("settings", {}), **definition["platforms"][platform],
               **engine["platforms"][platform], "profile": selected,
               "model_key": definition["model"], "engine": definition["engine"],
               "adapter": engine["adapter"], "engine_name": engine["name"]}
    runtime["log_file"] = f"logs/{platform}/{selected}/{engine['id']}.log"
    return {"profile": selected, "platform": platform, "model": model,
            "engine": engine, "runtime": runtime}
