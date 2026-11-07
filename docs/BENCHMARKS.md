# API performance benchmarks

Latest measured results: [Windows, November 7, 2026](BENCHMARK-2026-11-07.md).

Follow-up: [ngram storage on Kingston D: versus Samsung C:](NGRAM-SSD-RESULTS.md).

Further check: [instrumented A/B/A sequence](NGRAM-SSD-ABA-RESULTS.md), with
disk queues/latency, process I/O, paging counters and ADLX GPU telemetry.

Select a run profile with `--profile <key>`. New runs are stored under
`logs/benchmarks/<profile>/<UTC timestamp>/` and record the resolved model and
engine configuration plus actual server properties. Defaults adapt to the
loaded context; use `--prefill-sizes 0 4096 16384` to choose approximate input
sizes explicitly. Gufo timing extraction is currently implemented.

Run the suite against an idle Gufo server. The current default uses 131072-token
context; smaller loaded contexts receive a shorter default prefill suite:

```powershell
.\runtime\uv\uv.exe run --no-project --python 3.12 python common/benchmark.py
```

```bash
python3 common/benchmark.py
```

The same script can run on Ubuntu; only the hardware that actually executes
the model determines which platform the results validate. It does not restart
the model or change the configuration. Other clients should remain idle during
measurement. The local dashboard displays the benchmark as ordinary API work.

The default suite runs three trials per workload:

- English prose, Python code, and Slovak prose, each capped at 768 output tokens.
- Uncached prefill near 0K, 4K, 32K, and 128K input tokens, generating 64 tokens.

The 128K case targets approximately 130560 tokens to leave output headroom
under the loaded 131072-token limit. Gufo's actual token counts are recorded.
Calibration compares one and two copies of the same research-notes block;
larger prompts repeat that block. The block mixes prose and Python, but remains
synthetic and repetitive. It is not a long-document quality evaluation.

Thinking is disabled, temperature is zero and seed is 42. MTP and resident
vision follow the running server. `cache_prompt` and `cache_persist` are false;
the script rejects a result with nonzero cached prompt tokens. The model and
kernels are already loaded. This measures uncached prompt processing in a warm
runtime, not disk-to-memory loading. Generation responses can hit their token
cap, so incomplete stories or code do not establish a correctness failure.

Gufo reports prefill duration, decode duration, server-side TTFT, draft tokens
and accepted drafts. The script retains the complete response and summarizes
median rates. Its client wall-time sampling has approximately one-second
resolution; phase rates and TTFT use Gufo's precise server timers.
The 64-token continuations in prefill tests are short TG samples and should
not be compared directly with the longer generation trials.

New results are saved under `logs/benchmarks/<profile>/<UTC timestamp>/`:

- `metadata.json`: live properties, slots, model and launcher configuration.
- `*.request.json` and `*.response.json`: exact inputs and complete outputs.
- `*.telemetry.json`: dashboard host samples, when available.
- `trials.json`, `summary.json`, and `report.md`: measurements and median table.

Raw results are ignored by Git. A concise result report can be kept in `docs/`
with a link to the local evidence. Missing GPU sensors are not treated as zero.
Windows dedicated/shared GPU usage overlaps physical RAM accounting and must
not be added to operating-system RAM usage.
