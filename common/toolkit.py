"""Profile-based model verification, engine launch and API checks; stdlib only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.configuration import client_host, default_profile, read_json, resolve
from common.engines import server_command


def configuration(platform, profile=None):
    bundle = resolve(platform, profile)
    return bundle["model"], bundle["runtime"]


def verify_files(directory, manifest, sha256=False):
    directory = Path(directory).expanduser()
    for entry in manifest:
        path = directory / entry["path"]
        if not path.is_file():
            raise ValueError(f"Missing: {path}")
        if path.stat().st_size != entry["size"]:
            raise ValueError(f"Incorrect size: {path}")
        if sha256:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != entry["sha256"]:
                raise ValueError(f"SHA256 mismatch: {path}")
        print(f"Verified: {entry['path']}", flush=True)


def download_commands(uv, model, manifest, directory):
    """Group artifacts by their pinned repository, including optional sidecars."""
    groups = {}
    for entry in manifest:
        source = model.get("artifact_sources", {}).get(entry["path"], {})
        identity = (source.get("repository", model["repository"]),
                    source.get("revision", model["revision"]))
        groups.setdefault(identity, []).append(entry["path"])
    return [[uv, "tool", "run", "--python", "3.12", "--from", model["downloader"],
             "hf", "download", repository, *paths, "--revision", revision,
             "--local-dir", str(directory)]
            for (repository, revision), paths in groups.items()]


def request_json(url, payload=None, timeout=180):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=data, headers={"Content-Type": "application/json; charset=utf-8"})
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def smoke_test(base_url, model_id):
    base_url = base_url.rstrip("/")
    ready = request_json(f"{base_url}/ready", timeout=5)
    if ready.get("status") != "ready" or ready.get("model") != model_id:
        raise ValueError(f"Unexpected readiness response: {ready}")
    models = request_json(f"{base_url}/v1/models", timeout=5)
    if model_id not in [entry.get("id") for entry in models.get("data", [])]:
        raise ValueError("Expected model missing from /v1/models")
    payload = {"model": model_id, "messages": [{"role": "user", "content": "Reply with only this word: Hello"}],
               "max_tokens": 64, "temperature": 0, "stream": False,
               "chat_template_kwargs": {"enable_thinking": False}}
    started = time.monotonic()
    response = request_json(f"{base_url}/v1/chat/completions", payload)
    choices = response.get("choices") or [{}]
    answer = choices[0].get("message", {}).get("content", "")
    if response.get("model") != model_id or not isinstance(answer, str) or not answer.strip():
        raise ValueError("Model smoke test returned no text or an unexpected model")
    return {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "base_url": base_url,
            "model": model_id, "elapsed_seconds": time.monotonic() - started, "response": response}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("profiles", help="List available model/engine profiles")
    listing.add_argument("--platform", choices=("windows", "linux"), default="windows" if os.name == "nt" else "linux")
    for name in ("show", "verify", "download", "serve", "smoke"):
        command = commands.add_parser(name)
        command.add_argument("--platform", choices=("windows", "linux"),
                             default="windows" if os.name == "nt" else "linux")
        command.add_argument("--profile", help="Named run profile; defaults to config/defaults.json")
        command.add_argument("--runtime", help="Named engine runtime; defaults to the engine's selected runtime")
        if name == "show":
            command.add_argument("--field", choices=("profile", "log_file"))
        if name != "smoke":
            command.add_argument("--model-directory")
        if name == "verify":
            command.add_argument("--sha256", action="store_true")
        if name in ("serve", "smoke"):
            command.add_argument("--port", type=int)
        if name == "serve":
            command.add_argument("--binary")
            command.add_argument("--context", type=int)
            speculation = command.add_mutually_exclusive_group()
            speculation.add_argument("--mtp", dest="mtp", action="store_true")
            speculation.add_argument("--no-mtp", dest="mtp", action="store_false")
            command.set_defaults(mtp=None)
            command.add_argument("--dry-run", action="store_true")
            command.add_argument("--no-vision", dest="vision", action="store_false", default=None)
        if name == "smoke":
            command.add_argument("--output")
    args = parser.parse_args(argv)
    if args.command == "profiles":
        default = default_profile(args.platform)
        result = []
        for path in sorted((ROOT / "config/profiles").glob("*.json")):
            if args.platform not in read_json(path).get("platforms", {}):
                continue
            item = resolve(args.platform, path.stem)
            result.append({"profile": path.stem, "default": path.stem == default,
                           "model": item["model"]["id"], "engine": item["engine"]["name"],
                           "runtime": item["runtime"].get("engine_runtime"),
                           "engine_version": item["runtime"].get("engine_version"),
                           "context": item["runtime"]["context"]})
        print(json.dumps(result, indent=2))
        return
    bundle = resolve(args.platform, args.profile, runtime=args.runtime)
    model, profile = bundle["model"], bundle["runtime"]
    if args.command == "show":
        print(bundle["profile"] if args.field == "profile" else profile["log_file"] if args.field == "log_file" else json.dumps(bundle, indent=2))
        return
    manifest = read_json(ROOT / model["manifest"])
    for key in ("port", "context", "mtp", "vision"):
        value = getattr(args, key, None)
        if value is not None:
            profile[key] = value
    if not 1 <= profile["port"] <= 65535:
        parser.error("port must be between 1 and 65535")
    if profile["context"] < 1:
        parser.error("context must be positive")
    directory = Path(getattr(args, "model_directory", None) or profile["model_directory"]).expanduser()
    if args.command == "verify":
        verify_files(directory, manifest, args.sha256)
    elif args.command == "download":
        uv = shutil.which("uv")
        if args.platform == "windows" and (ROOT / "runtime/uv/uv.exe").is_file():
            uv = str(ROOT / "runtime/uv/uv.exe")
        if not uv:
            raise ValueError("Install uv before downloading; see the platform README.")
        for command in download_commands(uv, model, manifest, directory):
            subprocess.run(command, check=True)
    elif args.command == "serve":
        binary = Path(args.binary).expanduser() if args.binary else ROOT / profile["binary"]
        command = server_command(binary, directory, model, profile)
        if args.dry_run:
            print(json.dumps(command, ensure_ascii=False, indent=2))
            return
        verify_files(directory, manifest)
        if not binary.is_file():
            raise ValueError(f"Engine missing: {binary}; see the platform README.")
        print(f"Model: {model['name']} ({model['repository']})\n"
              f"Starting {bundle['engine']['name']} {profile.get('engine_version', '')} [{bundle['profile']}]: "
              f"http://{client_host(profile['host'])}:{profile['port']}/v1 ; context {profile['context']} ; "
              "stop with Ctrl+C.", flush=True)
        subprocess.run(command, check=True)
    elif args.command == "smoke":
        result = smoke_test(f"http://{client_host(profile['host'])}:{profile['port']}", model["id"])
        result["platform"] = args.platform
        result["profile"] = bundle["profile"]
        result["engine"] = profile["engine"]
        properties = request_json(f"http://{client_host(profile['host'])}:{profile['port']}/props")
        result["engine_version"] = properties.get("build_info", profile["engine_version"])
        result["server_properties"] = properties
        result["model_revision"] = model["revision"]
        output = Path(args.output) if args.output else ROOT / f"logs/{args.platform}/{bundle['profile']}/smoke-response.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"PASS: {result['response']['choices'][0]['message']['content']} ({output})")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
