# Ngram storage benchmark: Kingston D: versus Samsung C:

Follow-up: [fresh Kingston/Samsung/Kingston experiment](NGRAM-SSD-ABA-RESULTS.md)
did not reproduce the earlier Samsung slowdown. It includes physical disk
queues/latency, paging counters, and GPU clocks/temperature/power.

Only the ngram shard's active storage location changed. C: is Windows-reported Samsung SSD 980 PRO 2TB; D: is KINGSTON OM8TAP42048K1-A00.
The fourth shard's original D: filename is now a Windows symbolic link to the verified C: copy. Other model artifacts remain on D:.

Same executable SHA256, model artifacts, 131072-token context, one session, MTP draft cap seven, resident vision, prefill chunk 4096 and 2 GiB host cache.
Thinking off, temperature zero, seed 42, prompt cache reuse/persistence disabled. Three trials per workload; all rates below are medians.

Validation: all 24 request bodies and token counts match, all prompt-cache counts are zero, and 24/24 output texts are identical. Three calls are excluded calibration/warmup; 21 are measured trials.

## Generation

Each trial generated 768 tokens.

| Workload | Kingston tok/s | Samsung tok/s | Change |
|---|---:|---:|---:|
| English prose | 35.23 | 34.17 | -3.0% |
| Python code | 61.20 | 59.18 | -3.3% |
| Slovak prose | 29.52 | 28.79 | -2.5% |

## Uncached prefill

Each trial generated a 64-token continuation after processing repeated mixed prose/code input.

| Input tokens | Kingston tok/s | Samsung tok/s | Change | Kingston TTFT | Samsung TTFT |
|---:|---:|---:|---:|---:|---:|
| 21 | 133.1 | 132.9 | -0.2% | 0.161 s | 0.161 s |
| 4,230 | 1642.0 | 1677.9 | +2.2% | 2.595 s | 2.539 s |
| 32,654 | 1638.0 | 1620.6 | -1.1% | 20.023 s | 20.228 s |
| 130,523 | 1555.0 | 1544.9 | -0.7% | 84.222 s | 84.764 s |

## Interpretation and limitations

The Samsung placement did not improve performance overall in this workload.
Generation medians were 2.5-3.3% lower. Prefill changed between -1.1% and
+2.2%, with near-128K TTFT increasing by about 0.54 seconds. The ngram shard
remains active on C:, and Gufo is ready with 128K + MTP + vision.

This is a before/after application workload comparison, not a raw NVMe benchmark or a randomized crossover experiment. Gufo's ngram row cache and Windows file cache remain active. Disabling prompt reuse does not disable those caches. Copying, hash verification, model loading and prior requests affect cache state. Small differences can also reflect clocks, thermals and background activity; they cannot be attributed exclusively to the SSD.
The repetitive prefill corpus and 768-token generation samples do not cover every long-context or cache-miss-heavy workload.

## Evidence

- Kingston baseline: `logs\benchmarks\20261107T192242Z/`.
- Samsung run: `logs\benchmarks\flash-next-gufo\20261107T202543Z/`.
- Samsung `storage.json` records the resolved opened-file path on C: and the verified copy hash.
- Samsung `comparison.json` contains precise deltas and comparison checks.
- Runtime startup: `logs/windows/gufo-samsung.stdout.log`.
- Reproduction and placement: [NGRAM-SSD-COMPARISON.md](NGRAM-SSD-COMPARISON.md).
