"""Benchmark the running Gufo API; preserve every request, response and timing."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.configuration import client_host, resolve

PROMPTS = {
    "prose": "Write an original English science fiction story of at least 1200 words about a weather researcher on an ocean planet. Use continuous descriptive prose, dialogue, and a coherent plot. Begin the story immediately.",
    "code": "Write a complete Python module implementing a thread-safe in-memory LRU cache with optional per-entry TTL, a configurable capacity, get, put, delete, clear, and statistics. Use only the standard library. Include type annotations, docstrings, and unittest tests for expiry, eviction, updates, and concurrent access. Return only Python code, without Markdown fences.",
    "slovak": "Write entirely in natural Slovak with correct diacritics. Write an original story of at least 1200 words about a young engineer returning to a small mountain village to repair its old watermill. Include descriptive prose, dialogue, and a coherent plot. Begin the story immediately.",
}

BLOCK = """Field notes from a public engineering research project.
The monitoring station stands beside a river where changing seasons affect water flow, soil moisture, and electricity demand. Researchers compare observations from several sensors before drawing conclusions. A single reading can be misleading because instruments have different response times and calibration errors.
For each measurement, store the timestamp, unit, calibration version, and a confidence estimate. Missing data should remain distinguishable from a measured zero. When processing records, validate the schema before aggregation and preserve the original observations for later review.
The software uses a bounded queue between collection and analysis. Producers attach sequence numbers, while consumers reject duplicates and report gaps. A retry policy includes exponential backoff and a deadline. This prevents temporary network problems from creating unlimited work.
def moving_average(values, width):
    if width <= 0:
        raise ValueError("width must be positive")
    result = []
    for index in range(len(values)):
        window = values[max(0, index - width + 1):index + 1]
        result.append(sum(window) / len(window))
    return result
Experiments compare a baseline with a proposed change under the same operating conditions. Record both throughput and latency, including their variation. A faster mean can conceal long pauses, and a short benchmark cannot establish stability over several days.
The village council evaluates the project using maintenance costs, reliability, and practical benefits. Residents want understandable reports that explain uncertainty without hiding useful results. The next meeting will examine the evidence and decide which sensors need replacement.
End of field notes.

"""


def request_json(url, payload=None, timeout=1800):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')}") from error


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def summarize(rows):
    summary = []
    for name in dict.fromkeys(row["workload"] for row in rows if row["kind"] != "calibration"):
        group = [row for row in rows if row["workload"] == name and row["kind"] != "calibration"]
        entry = {"workload": name, "trials": len(group)}
        for key in ("prompt_tokens", "completion_tokens", "prefill_tps", "tg_tps", "prefill_seconds", "ttft_seconds", "wall_seconds", "draft_acceptance_percent"):
            values = [row[key] for row in group if row.get(key) is not None]
            if values:
                entry[key] = {"median": statistics.median(values), "min": min(values), "max": max(values)}
        summary.append(entry)
    return summary


def write_report(folder, rows, metadata):
    summary = summarize(rows)
    save(folder / "summary.json", summary)
    props = metadata["props"]
    mtp = any(slot.get("speculative") for slot in metadata["slots"])
    vision = props.get("modalities", {}).get("vision", False)
    lines = ["# Gufo API benchmark", "", "All rates are tokens per second. Values are medians; raw trials include ranges.",
             f"Model: {props['model_alias']}; profile: {metadata['configuration']['profile']}.",
             f"Thinking off; temperature 0; seed 42; MTP {'on' if mtp else 'off'}; vision {'resident' if vision else 'off'}; sessions: {props['total_slots']}.",
             "Prompt cache reuse and persistence disabled. Repeated mixed prose/code notes are a synthetic prefill workload.",
             f"0K means a minimal nonempty prompt. Loaded context: {props['default_generation_settings']['n_ctx']} tokens; prompts leave response headroom.", "",
             "| Workload | Trials | Input tokens | Output tokens | Prefill tok/s | TG tok/s | Prefill s | TTFT s | MTP accepted |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for item in summary:
        def value(key, digits=1):
            return f"{item[key]['median']:.{digits}f}" if key in item else "—"
        lines.append(f"| {item['workload']} | {item['trials']} | {value('prompt_tokens', 0)} | {value('completion_tokens', 0)} | {value('prefill_tps')} | {value('tg_tps')} | {value('prefill_seconds', 3)} | {value('ttft_seconds', 3)} | {value('draft_acceptance_percent')}% |")
    lines += ["", "Generation trials use a token cap, so responses can be truncated. These measure speed, not a formal quality score.",
              "Prefill trials generate only 64 tokens; their TG rates are short samples at that context length.",
              "TTFT is Gufo's server-side measurement. Wall time also includes request/response handling.",
              "Model weights and kernels are already loaded; uncached prefill does not mean a cold model load."]
    (folder / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int)
    parser.add_argument("--profile")
    parser.add_argument("--prefill-sizes", type=int, nargs="+", help="Approximate input token counts")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--generation-tokens", type=int, default=768)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    platform = "windows" if sys.platform == "win32" else "linux"
    bundle = resolve(platform, args.profile)
    if bundle["runtime"]["adapter"] != "gufo":
        parser.error("Benchmark timing extraction currently supports Gufo only")
    base = f"http://{client_host(bundle['runtime']['host'])}:{args.port or bundle['runtime']['port']}"
    props = request_json(base + "/props")
    if props.get("model_alias") != bundle["model"]["id"]:
        raise SystemExit("The running model does not match the selected profile; select the correct --profile or server --port.")
    slots = request_json(base + "/slots")
    if any(slot.get("is_processing") for slot in slots):
        raise SystemExit("Gufo is busy. Start the benchmark when the current requests finish.")
    context = props["default_generation_settings"]["n_ctx"]
    targets = args.prefill_sizes if args.prefill_sizes is not None else list(dict.fromkeys(
        [size for size in (0, 4096, 32768, 130560) if size < context - 128] + [min(130560, context - 512)]))
    if any(size < 0 or size >= context - 128 for size in targets):
        parser.error("Prefill sizes must leave at least 128 tokens below the loaded context limit")
    folder = ROOT / "logs/benchmarks" / bundle["profile"] / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    metadata = {"started_utc": datetime.now(timezone.utc).isoformat(), "props": props, "slots": slots,
                "configuration": bundle, "arguments": vars(args)}
    save(folder / "metadata.json", metadata)
    print(f"Results: {folder}", flush=True)
    rows = []
    pool = ThreadPoolExecutor(max_workers=1)

    def run(name, kind, prompt, max_tokens, trial):
        label = f"{len(rows) + 1:02d}-{name}-{trial}"
        payload = {"model": props["model_alias"], "messages": [{"role": "user", "content": prompt}],
                   "max_tokens": max_tokens, "temperature": 0, "seed": 42, "stream": False,
                   "cache_prompt": False, "cache_persist": False,
                   "chat_template_kwargs": {"enable_thinking": False}}
        save(folder / f"{label}.request.json", payload)
        print(f"START {label}: {len(prompt):,} characters, output cap {max_tokens}", flush=True)
        started = time.monotonic()
        started_timestamp = time.time()
        def timed_request():
            response = request_json(base + "/v1/chat/completions", payload)
            return response, time.time()
        future = pool.submit(timed_request)
        samples = []
        while not future.done():
            try:
                state = request_json("http://127.0.0.1:18081/api/state", timeout=2)
                samples.append({"elapsed_seconds": time.monotonic() - started, "host": state.get("host", {})})
            except Exception:
                pass
            elapsed = time.monotonic() - started
            if int(elapsed) // 20 > int(max(0, elapsed - 1.1)) // 20:
                print(f"WAIT {label}: {elapsed:.0f}s", flush=True)
            time.sleep(1)
        wall = time.monotonic() - started
        try:
            response, completed_timestamp = future.result()
            wall = completed_timestamp - started_timestamp
        except Exception as error:
            save(folder / f"{label}.error.json", {"error": str(error), "wall_seconds": wall, "samples": samples})
            raise
        save(folder / f"{label}.response.json", response)
        save(folder / f"{label}.telemetry.json", samples)
        usage = response["usage"]
        gufo = usage.get("gufo", {})
        prefill_ms = gufo.get("prefill_ms", 0)
        cached = usage.get("cached_tokens", 0)
        row = {"workload": name, "kind": kind, "trial": trial,
               "started_timestamp": started_timestamp, "completed_timestamp": completed_timestamp,
               "prompt_tokens": usage["prompt_tokens"], "completion_tokens": usage["completion_tokens"],
               "prefilled_tokens": gufo.get("prefill_tokens"), "cached_tokens": cached,
               "prefill_tps": usage.get("prompt_tokens_per_second"), "tg_tps": usage.get("completion_tokens_per_second"),
               "prefill_seconds": prefill_ms / 1000, "ttft_seconds": gufo.get("ttft_ms", 0) / 1000,
               "wall_seconds": wall, "queue_ms": gufo.get("queue_ms"),
               "draft_tokens": usage.get("draft_tokens", 0), "draft_accepted": usage.get("draft_tokens_accepted", 0),
               "draft_acceptance_percent": 100 * usage.get("draft_tokens_accepted", 0) / usage["draft_tokens"] if usage.get("draft_tokens") else None,
               "finish_reason": response["choices"][0].get("finish_reason"), "artifact": label}
        rows.append(row)
        save(folder / "trials.json", rows)
        write_report(folder, rows, metadata)
        print(f"DONE {label}: input={row['prompt_tokens']} output={row['completion_tokens']} PP={row['prefill_tps']:.1f} TG={row['tg_tps']:.1f} tok/s cached={cached}", flush=True)
        if cached:
            raise RuntimeError("Prompt cache was reused; do not report this as uncached prefill.")
        return row

    try:
        run("warmup", "calibration", "Reply with the word ready.", 32, 0)
        for trial in range(1, args.repeats + 1):
            for name, prompt in PROMPTS.items():
                run(name, "generation", prompt, args.generation_tokens, trial)
        prefix = "Read the following research notes.\n\n"
        suffix = "\nSummarize the main engineering principles in three concise sentences."
        first = run("calibrate-one-block", "calibration", prefix + BLOCK + suffix, 1, 0)
        second = run("calibrate-two-blocks", "calibration", prefix + BLOCK * 2 + suffix, 1, 0)
        per_block = second["prompt_tokens"] - first["prompt_tokens"]
        overhead = first["prompt_tokens"] - per_block
        if per_block <= 0:
            raise RuntimeError("Token calibration failed")
        save(folder / "token-calibration.json", {"tokens_per_block": per_block, "overhead": overhead})
        for target in targets:
            name = f"prefill-{round(target / 1024)}k"
            count = max(0, round((target - overhead) / per_block))
            prompt = prefix + BLOCK * count + suffix if target else "Explain briefly why engineers validate sensor readings."
            for trial in range(1, args.repeats + 1):
                run(name, "prefill", prompt, 64, trial)
        metadata["completed_utc"] = datetime.now(timezone.utc).isoformat()
        save(folder / "metadata.json", metadata)
        save(folder / "final-slots.json", request_json(base + "/slots"))
        print(f"COMPLETE: {folder / 'report.md'}", flush=True)
    finally:
        pool.shutdown(wait=True)


if __name__ == "__main__":
    main()
