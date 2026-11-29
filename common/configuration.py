"""Resolve a named model/engine profile for the selected operating system."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
KEY = re.compile(r"[a-z0-9][a-z0-9._-]*")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def default_profile(platform, root=ROOT):
    defaults = read_json(Path(root) / "config/defaults.json")
    return defaults.get("linux_profile", defaults["profile"]) if platform == "linux" else defaults["profile"]


def client_host(host):
    """Connect locally when the server listens on all IPv4 interfaces."""
    return "127.0.0.1" if host == "0.0.0.0" else host


def registry_item(root, group, name):
    if not isinstance(name, str) or not KEY.fullmatch(name):
        raise ValueError(f"Invalid {group} key: {name!r}")
    path = root / "config" / group / f"{name}.json"
    if not path.is_file():
        raise ValueError(f"Unknown {group} key: {name}")
    return read_json(path)


def engine_runtime(engine, platform, name=None):
    """Return (name, settings) for an engine installation on one platform.

    An engine platform either lists named ``runtimes`` with a selected default
    ``runtime``, or is itself a single installation.
    """
    installation = engine["platforms"][platform]
    if "runtimes" not in installation:
        if name is not None:
            raise ValueError(f"Engine {engine['id']} has no named {platform} runtimes")
        return None, dict(installation)
    selected = name or installation["runtime"]
    if selected not in installation["runtimes"]:
        known = ", ".join(installation["runtimes"])
        raise ValueError(f"Unknown {engine['id']} {platform} runtime: {selected} (configured: {known})")
    common = {key: value for key, value in installation.items() if key not in ("runtime", "runtimes")}
    return selected, {**common, **installation["runtimes"][selected]}


def resolve(platform, profile=None, root=ROOT, runtime=None):
    root = Path(root)
    if platform not in ("windows", "linux"):
        raise ValueError(f"Unsupported platform: {platform}")
    selected = profile or default_profile(platform, root)
    definition = registry_item(root, "profiles", selected)
    model = registry_item(root, "models", definition["model"])
    engine = registry_item(root, "engines", definition["engine"])
    if platform not in definition.get("platforms", {}) or platform not in engine.get("platforms", {}):
        raise ValueError(f"Profile {selected} has no {platform} configuration")
    runtime_name, installation = engine_runtime(engine, platform, runtime)
    settings = {**definition.get("settings", {}), **definition["platforms"][platform],
                **installation, "profile": selected,
                "model_key": definition["model"], "engine": definition["engine"],
                "adapter": engine["adapter"], "engine_name": engine["name"]}
    if runtime_name is not None:
        settings["engine_runtime"] = runtime_name
    settings["log_file"] = f"logs/{platform}/{selected}/{engine['id']}.log"
    return {"profile": selected, "platform": platform, "model": model,
            "engine": engine, "runtime": settings}
