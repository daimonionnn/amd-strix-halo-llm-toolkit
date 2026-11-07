# Windows benchmark results: November 7, 2026

Qwen3.8-Flash-Next UD-Q4_K_XL on Ryzen AI Max+ 395 / Radeon 8060S, 128 GiB
physical RAM, Windows 11, AMD driver 32.0.32015.7029. Runtime:
Gufo `0.31.0-wddm.1`, based on `be7bd3be303f6d0f6c24f8ef544d0798b4281684`.
The current GPU reservation was retained. Context 131072, one session,
prefill chunk 4096, 2 GiB host cache, shared Q8_0 MTP head, adaptive draft cap
seven, BF16 vision projector resident. No image inputs were used in this suite.

All figures below are medians of three trials. Thinking was off, temperature
zero, seed 42. Prompt-cache reuse and persistence were disabled; every measured
request reported zero cached tokens. Model weights and kernels were already
loaded. The suite included one excluded warmup and two excluded token-count
calibration calls, plus 21 measured requests.

## Generation

Each trial generated 768 tokens. The requested stories and code were longer
than the cap, so these are throughput samples rather than completed tasks or
a formal quality evaluation. Prompts were written in English; the Slovak
workload explicitly requested Slovak prose with diacritics.

| Workload | Input tokens | TG tok/s | Accepted MTP drafts |
|---|---:|---:|---:|
| English prose | 54 | 35.2 | 51.7% |
| Python code | 83 | 61.2 | 78.6% |
| Slovak prose | 70 | 29.5 | 46.0% |

Draft acceptance is accepted draft tokens divided by proposed draft tokens.
It is not the fraction of all generated tokens or a measured speedup over AR.
No AR comparison was performed. Token rates across languages do not directly
compare words per second because tokenization differs.

## Uncached prefill

The corpus repeats mixed English engineering notes and Python code. This is
a synthetic, repetitive input rather than a diverse real-world 128K document.
Each prefill trial generated a 64-token continuation.

| Requested size | Actual input tokens | Prefill tok/s | Prefill time | Time to first token | TG tok/s after prefill |
|---|---:|---:|---:|---:|---:|
| 0K | 21 | 133.1 | 0.158 s | 0.161 s | 39.3 |
| 4K | 4,230 | 1,642.0 | 2.576 s | 2.595 s | 38.5 |
| 32K | 32,654 | 1,638.0 | 19.935 s | 20.023 s | 37.6 |
| Near 128K | 130,523 | 1,555.0 | 83.935 s | 84.222 s | 38.1 |

The minimal prompt's rate is dominated by fixed setup overhead. Near-128K
prefill ranged from 1552.7 to 1555.1 tokens/s. All three near-limit requests
completed successfully with MTP and vision enabled, followed by normal idle
server state. This validates near-limit processing for this workload; it does
not establish long-document retrieval accuracy or extended stability.

## Evidence and reproduction

Run [common/benchmark.py](../common/benchmark.py); see
[benchmark method](BENCHMARKS.md). Complete prompts, responses, telemetry,
precise per-trial timing and build identity are saved in the ignored local
directory `logs/benchmarks/20261107T192242Z/`.
Its `report.md`, `summary.json` and `trials.json` contain the generated report
and raw rates. `hardware.json` records CPU, driver and executable/patch hashes.
The server remained configured at 131072 tokens after the suite.
