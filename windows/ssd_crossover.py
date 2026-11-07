"""Run Kingston/Samsung/Kingston with read-only telemetry and restore Samsung."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
HIDDEN = 0x08000000
PROFILE = "flash-next-gufo"


def get(endpoint):
    with urlopen("http://127.0.0.1:18080" + endpoint, timeout=3) as response:
        return json.load(response)


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main():
    shell = shutil.which("pwsh.exe")
    if not shell:
        raise RuntimeError("PowerShell 7 is required")
    if any(slot.get("is_processing") for slot in get("/slots")):
        raise RuntimeError("Gufo is busy")
    initial_props = get("/props")
    folder = ROOT / "logs/experiments/ngram-aba" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    print(f"Experiment: {folder}", flush=True)
    stage_file, stop_file = folder / "stage.json", folder / "stop-collector"
    state = {"experiment": str(folder), "started_utc": datetime.now(timezone.utc).isoformat(),
             "initial_props": initial_props, "sequence": ["A1-Kingston", "B-Samsung", "A2-Kingston"],
             "cooldown_seconds": 30, "legs": [], "status": "running"}
    binary = ROOT / "runtime/gufo-v0.31.0-wddm/gufo.exe"
    state["executable_sha256"] = hashlib.file_digest(binary.open("rb"), "sha256").hexdigest()

    def stage(leg, name, **details):
        value = {"leg": leg, "stage": name, "timestamp": time.time(), **details}
        save(stage_file, value)
        state["current"] = value
        save(folder / "state.json", state)

    def ps(script, *args):
        result = subprocess.run([shell, "-NoProfile", "-File", str(ROOT / "windows" / script), *args],
                                cwd=ROOT, text=True, capture_output=True, creationflags=HIDDEN)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        return result.stdout

    server_workers = []
    def stop_server():
        try:
            if any(slot.get("is_processing") for slot in get("/slots")):
                raise RuntimeError("Gufo has an active request; refusing to interrupt it")
        except (OSError, ValueError):
            pass
        print(ps("Stop-Model.ps1", "-Profile", PROFILE).strip(), flush=True)
        for worker in server_workers:
            try:
                worker.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        server_workers.clear()

    def start_server(directory):
        with (directory / "server.stdout.log").open("w", encoding="utf-8") as stdout, \
             (directory / "server.stderr.log").open("w", encoding="utf-8") as stderr:
            worker = subprocess.Popen([shell, "-NoProfile", "-File", str(ROOT / "windows/Start-Model.ps1"),
                                       "-Profile", PROFILE], cwd=ROOT, stdout=stdout, stderr=stderr,
                                      creationflags=HIDDEN)
        server_workers.append(worker)
        for _ in range(240):
            if worker.poll() is not None:
                raise RuntimeError(f"Launcher exited: inspect {directory}")
            try:
                props = get("/props")
                slots = get("/slots")
                assert props["build_info"] == initial_props["build_info"]
                assert props["default_generation_settings"]["n_ctx"] == 131072
                assert props["modalities"]["vision"] and all(slot["speculative"] for slot in slots)
                save(directory / "props.json", props)
                return
            except (OSError, ValueError):
                time.sleep(1)
        raise RuntimeError("Server readiness timeout")

    stage("setup", "collector")
    collector_log = (folder / "collector.log").open("w", encoding="utf-8")
    collector = subprocess.Popen([sys.executable, str(ROOT / "windows/experiment_telemetry.py"),
                                  "--output", str(folder / "telemetry.jsonl"), "--stage-file", str(stage_file),
                                  "--stop-file", str(stop_file)], cwd=ROOT, stdout=collector_log,
                                 stderr=subprocess.STDOUT, creationflags=HIDDEN)
    benchmark = None
    failure = None
    try:
        time.sleep(3)
        if collector.poll() is not None:
            raise RuntimeError("Telemetry collector failed")
        for label, drive in (("A1-Kingston", "Kingston"), ("B-Samsung", "Samsung"), ("A2-Kingston", "Kingston")):
            leg = folder / label
            leg.mkdir()
            stage(label, "switch")
            stop_server()
            placement = json.loads(ps("Select-NgramDrive.ps1", "-Drive", drive))
            save(leg / "storage.json", placement)
            print(f"{label}: opened ngram {placement['opened_path']}", flush=True)
            stage(label, "load")
            start_server(leg)
            stage(label, "cooldown")
            print(f"{label}: ready; cooling down 30 seconds", flush=True)
            for _ in range(30):
                time.sleep(1)
            stage(label, "benchmark")
            benchmark = subprocess.Popen([sys.executable, str(ROOT / "common/benchmark.py"), "--profile", PROFILE],
                                          cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                          text=True, encoding="utf-8", creationflags=HIDDEN)
            results = None
            with (leg / "benchmark.log").open("w", encoding="utf-8") as log:
                for line in benchmark.stdout:
                    log.write(line)
                    log.flush()
                    print(f"[{label}] {line.rstrip()}", flush=True)
                    if line.startswith("Results: "):
                        results = Path(line.strip()[9:])
                    stage(label, "benchmark", progress=line.strip())
            if benchmark.wait() != 0 or results is None:
                raise RuntimeError(f"Benchmark failed: {leg}")
            metadata = json.loads((results / "metadata.json").read_text(encoding="utf-8"))
            if not metadata.get("completed_utc"):
                raise RuntimeError("Benchmark did not complete")
            entry = {"leg": label, "drive": drive, "benchmark_directory": str(results), "storage": placement}
            state["legs"].append(entry)
            save(leg / "run.json", entry)
            benchmark = None
        state["status"] = "completed"
    except BaseException as error:
        failure = error
        state.update(status="failed", error=str(error))
    finally:
        if benchmark and benchmark.poll() is None:
            benchmark.terminate()
            benchmark.wait(timeout=10)
            time.sleep(3)
        try:
            restore = folder / "restore-samsung"
            restore.mkdir(exist_ok=True)
            stage("restore", "restore-samsung")
            stop_server()
            save(restore / "storage.json", json.loads(ps("Select-NgramDrive.ps1", "-Drive", "Samsung")))
            start_server(restore)
            state["restored_samsung"] = True
        except BaseException as error:
            state.update(restore_error=str(error), restored_samsung=False)
        stop_file.touch()
        try:
            collector.wait(timeout=10)
        except subprocess.TimeoutExpired:
            collector.terminate()
            collector.wait(timeout=5)
        collector_log.close()
        state["completed_utc"] = datetime.now(timezone.utc).isoformat()
        save(folder / "state.json", state)
    if failure:
        raise failure
    if not state.get("restored_samsung"):
        raise RuntimeError("Experiment completed but Samsung restoration needs attention")
    print(f"COMPLETE: {folder}", flush=True)


if __name__ == "__main__":
    main()
