"""Validate an A/B/A run and correlate performance with sampled telemetry."""
import argparse
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def weighted(values):
    pairs = [(value, weight) for value, weight in values if value is not None and weight > 0]
    total = sum(weight for _, weight in pairs)
    return sum(value * weight for value, weight in pairs) / total if total else None


def telemetry_summary(samples, windows):
    selected = []
    for previous, sample in zip(samples, samples[1:]):
        start, end = previous["timestamp"], sample["timestamp"]
        duration = sum(max(0, min(end, right) - max(start, left)) for left, right in windows)
        if duration > 0:
            selected.append((sample, duration))
    duration = sum(weight for _, weight in selected)
    result = {"duration_seconds": duration, "samples": len(selected), "disks": {}, "logical_process_io": []}
    for prefix, label in (("0 ", "Samsung-C"), ("1 ", "Kingston-D")):
        values = [(next((disk for name, disk in sample["disks"].items() if name.startswith(prefix)), {}), weight)
                  for sample, weight in selected]
        if not any(disk for disk, _ in values):
            result["disks"][label] = {key: None for key in (
                "physical_read_mib", "physical_write_mib", "read_operations_approx", "write_operations_approx",
                "read_latency_ms_io_weighted", "write_latency_ms_io_weighted", "mean_queue",
                "max_sample_avg_queue", "max_current_queue", "busy_percent_mean")}
            continue
        read_ops = sum((disk.get("read_iops") or 0) * weight for disk, weight in values)
        write_ops = sum((disk.get("write_iops") or 0) * weight for disk, weight in values)
        read_latency = sum((disk.get("read_latency_s") or 0) * (disk.get("read_iops") or 0) * weight for disk, weight in values)
        write_latency = sum((disk.get("write_latency_s") or 0) * (disk.get("write_iops") or 0) * weight for disk, weight in values)
        result["disks"][label] = {
            "physical_read_mib": sum((disk.get("read_bytes_s") or 0) * weight for disk, weight in values) / 2**20,
            "physical_write_mib": sum((disk.get("write_bytes_s") or 0) * weight for disk, weight in values) / 2**20,
            "read_operations_approx": read_ops, "write_operations_approx": write_ops,
            "read_latency_ms_io_weighted": 1000 * read_latency / read_ops if read_ops else None,
            "write_latency_ms_io_weighted": 1000 * write_latency / write_ops if write_ops else None,
            "mean_queue": weighted([(disk.get("avg_queue"), weight) for disk, weight in values]),
            "max_sample_avg_queue": max((disk.get("avg_queue") or 0 for disk, _ in values), default=None),
            "max_current_queue": max((disk.get("queue") or 0 for disk, _ in values), default=None),
            "busy_percent_mean": weighted([(max(0, min(100, 100-disk["idle_percent"])) if "idle_percent" in disk else None, weight) for disk, weight in values]),
        }
    valid_adlx = [(sample["adlx"], weight) for sample, weight in selected
                  if sample.get("adlx", {}).get("timestamp") is not None and
                  abs(sample["timestamp"] - sample["adlx"]["timestamp"]) < 2.5]
    for key in ("clock_mhz", "temperature_c", "power_w"):
        result["gpu_" + key + "_mean"] = weighted([(adlx.get(key), weight) for adlx, weight in valid_adlx])
        result["gpu_" + key + "_max"] = max((adlx[key] for adlx, _ in valid_adlx if adlx.get(key) is not None), default=None)
    result["cpu_performance_percent_mean"] = weighted([(sample.get("cpu_performance_percent"), weight) for sample, weight in selected])
    page_reads = [(sample["paging"].get("page_read_iops"), weight) for sample, weight in selected]
    page_inputs = [(sample["paging"].get("pages_input_s"), weight) for sample, weight in selected]
    result["page_read_operations_approx"] = sum(value * weight for value, weight in page_reads if value is not None) if any(value is not None for value, _ in page_reads) else None
    result["page_input_pages_approx"] = sum(value * weight for value, weight in page_inputs if value is not None) if any(value is not None for value, _ in page_inputs) else None
    result["minimum_available_ram_gib"] = min((sample["host"]["memory_available"] / 2**30 for sample, _ in selected if sample["host"].get("memory_available") is not None), default=None)
    processes = {}
    for sample, weight in selected:
        for process in sample["top_process_io"]:
            key = f"{process['name']} (PID {process['pid']})"
            entry = processes.setdefault(key, {"name": key, "logical_read_mib": 0, "logical_write_mib": 0})
            entry["logical_read_mib"] += (process.get("logical_read_bytes_s") or 0) * weight / 2**20
            entry["logical_write_mib"] += (process.get("logical_write_bytes_s") or 0) * weight / 2**20
    result["logical_process_io"] = sorted(processes.values(), key=lambda item: item["logical_read_mib"]+item["logical_write_mib"], reverse=True)[:12]
    return result


def analyze(folder):
    def fmt(value, digits=1):
        return f"{value:.{digits}f}" if value is not None else "unavailable"
    state = read(folder / "state.json")
    if state["status"] != "completed" or len(state["legs"]) != 3 or not state.get("restored_samsung"):
        raise ValueError("The complete A/B/A sequence and Samsung restoration are required")
    samples = [json.loads(line) for line in (folder / "telemetry.jsonl").read_text(encoding="utf-8").splitlines()]
    results = {"experiment": folder.relative_to(ROOT).as_posix(), "legs": [], "comparisons": []}
    reference_requests, reference_outputs, reference_config = None, None, None
    for leg in state["legs"]:
        directory = Path(leg["benchmark_directory"])
        trials = read(directory / "trials.json")
        metadata = read(directory / "metadata.json")
        requests = [read(directory / (trial["artifact"] + ".request.json")) for trial in trials]
        outputs = [read(directory / (trial["artifact"] + ".response.json"))["choices"][0]["message"]["content"] for trial in trials]
        if reference_requests is None:
            reference_requests, reference_outputs, reference_config = requests, outputs, metadata["configuration"]
        assert requests == reference_requests, "Request bodies differ between legs"
        assert metadata["configuration"] == reference_config, "Resolved settings differ"
        assert metadata["props"]["build_info"] == state["initial_props"]["build_info"]
        assert len(trials) == 24 and all(trial["cached_tokens"] == 0 for trial in trials)
        measured = [trial for trial in trials if trial["kind"] != "calibration"]
        windows = [(trial["started_timestamp"], trial["completed_timestamp"]) for trial in measured]
        metrics = telemetry_summary(samples, windows)
        summary = {item["workload"]: item for item in read(directory / "summary.json")}
        per_workload = {}
        for name in summary:
            group = [trial for trial in measured if trial["workload"] == name]
            assert len(group) == 3
            assert all(trial["completed_timestamp"] > trial["started_timestamp"] for trial in group)
            phase_windows = []
            for trial in group:
                start, end = trial["started_timestamp"], trial["completed_timestamp"]
                boundary = min(end, start + trial["ttft_seconds"])
                phase_windows.append((start, boundary) if trial["kind"] == "prefill" else (boundary, end))
            per_workload[name] = telemetry_summary(samples, phase_windows)
        result = {**leg, "summary": summary, "telemetry": metrics, "phase_telemetry": per_workload,
                  "identical_outputs_to_a1": sum(a == b for a, b in zip(reference_outputs, outputs))}
        results["legs"].append(result)
    a1, b, a2 = results["legs"]
    for name in a1["summary"]:
        metric = "prefill_tps" if name.startswith("prefill-") else "tg_tps"
        rates = [leg["summary"][name][metric]["median"] for leg in results["legs"]]
        control = (rates[0] + rates[2]) / 2
        results["comparisons"].append({"workload": name, "metric": metric, "A1": rates[0], "B": rates[1], "A2": rates[2],
                                        "B_vs_mean_A_percent": (rates[1] / control - 1) * 100,
                                        "A2_vs_A1_percent": (rates[2] / rates[0] - 1) * 100})
    (folder / "analysis.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    lines = ["# Ngram SSD A/B/A experiment", "", f"Evidence: `{results['experiment']}/`.", "",
             "Sequence: fresh Kingston, Samsung, fresh Kingston. Same binary, 128K + MTP + vision, three trials per workload, same 30-second post-load cooldown. Samsung placement was restored after completion.",
             "All request bodies and resolved settings match across legs; prompt-cache reuse was zero. Windows file cache and Gufo's row cache remained active. No reboot, cache purge, power-profile change or background-service shutdown was performed.", "",
             "## Median throughput", "", "Rates are tokens/s. B is compared with the mean of the two A medians.", "",
             "| Workload | A1 Kingston | B Samsung | A2 Kingston | B vs mean A | A2 vs A1 |", "|---|---:|---:|---:|---:|---:|"]
    for item in results["comparisons"]:
        lines.append(f"| {item['workload']} | {item['A1']:.2f} | {item['B']:.2f} | {item['A2']:.2f} | {item['B_vs_mean_A_percent']:+.2f}% | {item['A2_vs_A1_percent']:+.2f}% |")
    lines += ["", "## GPU and paging during measured requests", "",
              "| Leg | GPU MHz mean | GPU temperature mean/max C | GPU power mean W | Page-read operations (approx.) | Minimum free RAM GiB |",
              "|---|---:|---:|---:|---:|---:|"]
    for leg in results["legs"]:
        t = leg["telemetry"]
        lines.append(f"| {leg['leg']} | {fmt(t['gpu_clock_mhz_mean'],0)} | {fmt(t['gpu_temperature_c_mean'])}/{fmt(t['gpu_temperature_c_max'])} | {fmt(t['gpu_power_w_mean'])} | {fmt(t['page_read_operations_approx'])} | {fmt(t['minimum_available_ram_gib'])} |")
    lines += ["", "## Physical disk activity during measured requests", "",
              "Read latency is weighted by sampled read-operation counts. Null means no sampled reads, not zero latency. Volumes are estimated by integrating one-second rates over request windows.", "",
              "| Leg | Physical SSD | Read MiB | Write MiB | Read latency ms | Mean queue | Max sampled mean queue | Mean busy % |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    for leg in results["legs"]:
        for disk, t in leg["telemetry"]["disks"].items():
            latency = f"{t['read_latency_ms_io_weighted']:.3f}" if t["read_latency_ms_io_weighted"] is not None else "unavailable"
            lines.append(f"| {leg['leg']} | {disk} | {fmt(t['physical_read_mib'],2)} | {fmt(t['physical_write_mib'],2)} | {latency} | {fmt(t['mean_queue'],4)} | {fmt(t['max_sample_avg_queue'],4)} | {fmt(t['busy_percent_mean'],2)} |")
    lines += ["", "## Measurement limits", "",
              "PDH physical-disk counters include all processes and partitions on that SSD. Process IO counters are logical IO, including cached file/device/network operations; they cannot attribute individual physical reads to a process. Top logical-IO processes and per-workload phase data are retained in analysis.json.",
              "Memory Page Reads/sec includes hard faults involving mapped files and executable images as well as pagefile reads. Its totals do not by themselves show pagefile pressure; see Microsoft's counter definitions linked from the protocol.",
              "Telemetry is sampled once per second, so subsecond bursts and boundary attribution have limited resolution. ADLX measurements are driver-reported GPU values; CPU temperature and exact throttling causes were not measured. A/B/A controls some time drift but is not randomized, and the repeated corpus favors caches. These results apply to this warm application workload, not raw NVMe specifications.",
              "The collector and benchmark write small logs to C: in every leg. Loading and cooldown samples are retained but excluded from measured-request summaries. No sensor value is replaced with zero when unsupported.", "",
              "ADLX SDK commit: `32b5a740d42295c5dfe9026b9f52683da0f3af91`. The helper uses read-only performance APIs. Reproduction: `windows/ssd_crossover.py`, `windows/experiment_telemetry.py`, `windows/Select-NgramDrive.ps1`."]
    report = ROOT / "docs/NGRAM-SSD-ABA-RESULTS.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(report)
    print(json.dumps(results["comparisons"], indent=2))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    args = parser.parse_args()
    analyze(args.experiment.resolve())
