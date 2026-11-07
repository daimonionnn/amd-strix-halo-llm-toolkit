"""Read-only PDH disk/process/paging and ADLX telemetry for crossover runs."""
import argparse
import ctypes as c
from ctypes import wintypes as w
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from windows.telemetry import HostTelemetry, CounterValue


class ExperimentTelemetry(HostTelemetry):
    def __init__(self):
        super().__init__()
        self.pdh.PdhGetFormattedCounterValue.argtypes = [c.c_void_p, w.DWORD, c.POINTER(w.DWORD), c.POINTER(CounterValue)]
        self.missing_counters = []
        paths = {
            "read_bytes_s": r"\PhysicalDisk(*)\Disk Read Bytes/sec",
            "write_bytes_s": r"\PhysicalDisk(*)\Disk Write Bytes/sec",
            "read_iops": r"\PhysicalDisk(*)\Disk Reads/sec",
            "write_iops": r"\PhysicalDisk(*)\Disk Writes/sec",
            "read_latency_s": r"\PhysicalDisk(*)\Avg. Disk sec/Read",
            "write_latency_s": r"\PhysicalDisk(*)\Avg. Disk sec/Write",
            "queue": r"\PhysicalDisk(*)\Current Disk Queue Length",
            "avg_queue": r"\PhysicalDisk(*)\Avg. Disk Queue Length",
            "idle_percent": r"\PhysicalDisk(*)\% Idle Time",
            "process_pid": r"\Process(*)\ID Process",
            "process_read_bytes_s": r"\Process(*)\IO Read Bytes/sec",
            "process_write_bytes_s": r"\Process(*)\IO Write Bytes/sec",
            "process_cpu": r"\Process(*)\% Processor Time",
            "page_read_iops": r"\Memory\Page Reads/sec",
            "pages_input_s": r"\Memory\Pages Input/sec",
            "page_write_iops": r"\Memory\Page Writes/sec",
            "pages_output_s": r"\Memory\Pages Output/sec",
            "cpu_performance_percent": r"\Processor Information(_Total)\% Processor Performance",
        }
        for name, path in paths.items():
            handle = c.c_void_p()
            status = self.pdh.PdhAddEnglishCounterW(self.query, path, 0, c.byref(handle))
            if status == 0:
                self.counters[name] = handle
            else:
                self.missing_counters.append({"name": name, "status": status})
        self.pdh.PdhCollectQueryData(self.query)

    def scalar(self, name):
        if name not in self.counters:
            return None
        value = CounterValue()
        status = self.pdh.PdhGetFormattedCounterValue(self.counters[name], 0x200, None, c.byref(value))
        return value.double if status == 0 and value.status in (0, 1) else None

    def detailed_sample(self):
        host = self.sample()
        disk_fields = ("read_bytes_s", "write_bytes_s", "read_iops", "write_iops",
                       "read_latency_s", "write_latency_s", "queue", "avg_queue", "idle_percent")
        disks = {}
        for field in disk_fields:
            for name, value in self.counter(field):
                if name != "_Total":
                    disks.setdefault(name, {})[field] = value
        pids = dict(self.counter("process_pid"))
        reads = dict(self.counter("process_read_bytes_s"))
        writes = dict(self.counter("process_write_bytes_s"))
        cpu = dict(self.counter("process_cpu"))
        processes = [{"name": name, "pid": int(pid), "logical_read_bytes_s": reads.get(name),
                      "logical_write_bytes_s": writes.get(name), "cpu_percent_all_threads": cpu.get(name)}
                     for name, pid in pids.items() if name not in ("_Total", "Idle")]
        processes.sort(key=lambda item: (item["logical_read_bytes_s"] or 0) +
                       (item["logical_write_bytes_s"] or 0), reverse=True)
        top = processes[:15]
        for process in processes:
            if process["name"].lower().startswith("gufo") and process not in top:
                top.append(process)
        paging = {key: self.scalar(key) for key in ("page_read_iops", "pages_input_s", "page_write_iops", "pages_output_s")}
        return {"timestamp": time.time(), "host": host, "disks": disks, "top_process_io": top,
                "paging": paging, "cpu_performance_percent": self.scalar("cpu_performance_percent")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage-file", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--samples", type=int)
    args = parser.parse_args()
    telemetry = ExperimentTelemetry()
    latest = {}
    helper = ROOT / "runtime/adlx-metrics/adlx-metrics.exe"
    adlx = subprocess.Popen([str(helper), "7200"], stdout=subprocess.PIPE, text=True) if helper.is_file() else None

    def read_adlx():
        for line in adlx.stdout:
            try:
                latest.clear()
                latest.update(json.loads(line))
            except ValueError:
                pass

    if adlx:
        threading.Thread(target=read_adlx, daemon=True).start()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    (args.output.parent / "collector-metadata.json").write_text(json.dumps({
        "missing_counters": telemetry.missing_counters,
        "process_io_note": "Process IO counters are logical IO and can include cached file, device and network operations; they are not physical disk attribution.",
        "sample_interval_seconds": 1, "adlx_sdk_commit": "32b5a740d42295c5dfe9026b9f52683da0f3af91"}, indent=2))
    try:
        with args.output.open("w", encoding="utf-8", buffering=1) as output:
            count = 0
            while not args.stop_file.exists() and (args.samples is None or count < args.samples):
                started = time.monotonic()
                row = telemetry.detailed_sample()
                row["adlx"] = dict(latest)
                try:
                    row["stage"] = json.loads(args.stage_file.read_text(encoding="utf-8-sig"))
                except (OSError, ValueError):
                    row["stage"] = None
                try:
                    with urlopen("http://127.0.0.1:18081/api/state", timeout=0.5) as response:
                        state = json.load(response)
                    row["server"] = {key: state.get(key) for key in ("connected", "phase", "context_used", "processing", "slots")}
                except Exception:
                    row["server"] = None
                output.write(json.dumps(row, separators=(",", ":")) + "\n")
                count += 1
                time.sleep(max(0, 1 - (time.monotonic() - started)))
    finally:
        telemetry.close()
        if adlx:
            adlx.terminate()
            adlx.wait(timeout=10)


if __name__ == "__main__":
    main()
