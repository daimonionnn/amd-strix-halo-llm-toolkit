# Benchmarks

Measured results are listed first, followed by public comparisons and the
benchmark method. Dates identify measurements, not filenames. All rates are
in tokens/s unless stated otherwise. Raw evidence remains in ignored `logs/`.

## Result index

| Model / quantization | Engine | OS | Measured date | Result |
|---|---|---|---|---|
| Qwen3.8-Flash-Next UD-Q4_K_XL | Gufo 0.31.0-wddm.1 | Windows 11 | 2026-11-07 | [Fresh SSD A/B/A, latest controlled local sequence](#flash-next-windows-ssd-aba) |
| Qwen3.8-Flash-Next UD-Q4_K_XL | Gufo 0.31.0-wddm.1 | Windows 11 | 2026-11-07 | [Initial full suite](#flash-next-windows-baseline) |
| Qwen3.8-Flash-Next UD-Q4_K_XL | Gufo 0.31.0-wddm.1 | Windows 11 | 2026-11-07 | [Initial SSD before/after](#flash-next-windows-ssd-before-after) |

Public-source research was recorded on **2026-11-08**:
[comparison with Linux Strix Halo measurements](#public-comparison).
Native Ubuntu GPU benchmarks have not been run in this project.

## Tested local configuration

The three local records below share this configuration. The original GPU
reservation, driver, power settings and existing 96 GiB page file were retained.
Storage placement and evidence paths are specified in each record.

| Field | Tested value |
|---|---|
| Hardware | MS-S1 MAX, Ryzen AI Max+ 395, Radeon 8060S (`gfx1151`), 128 GiB RAM |
| OS / driver | Windows 11, build 26200; AMD driver `32.0.32015.7029` |
| Engine | Local Gufo `0.31.0-wddm.1`, WDDM memory-accounting patch |
| Upstream engine commit | `be7bd3be303f6d0f6c24f8ef544d0798b4281684` (v0.31.0) |
| Executable SHA256 | `31DC544BC8D8CE6D59C58A001D8CB55E0958A160B8064D5458EC37601982F98B` |
| GPU runtime | Bundled TheRock ROCm 10.0.0 |
| Model | Unsloth Qwen3.8-Flash-Next UD-Q4_K_XL |
| Model revision | `d96201194f103c906994f283f504209dc8d2a10c` |
| MTP / vision | Shared-Q8_0 MTP, adaptive draft cap seven; BF16 projector resident |
| Context / sessions | 131072 tokens / one session |
| Prefill / host cache | Chunk 4096 / 2 GiB |
| Benchmark sampling | Thinking off, temperature zero, seed 42 |
| Repetitions | Three measured trials per workload; medians reported |
| Output limits | 768 tokens for generation; 64 for prefill cases |
| Prompt cache | Reuse/persistence disabled; zero cached prompt tokens verified |

Model file hashes: [manifest](../models/qwen3.8-flash-next/manifest.json).
Build provenance: [BUILD-WDDM.md](BUILD-WDDM.md) and
[build manifest](../config/builds/gufo-wddm.json).
Windows file caching and Gufo's ngram row cache remained active. Disabling
prompt reuse does not disable those caches. No image inputs were benchmarked.

<a id="flash-next-windows-ssd-aba"></a>

## Flash-Next / Windows / Gufo 0.31.0-wddm.1: SSD A/B/A

Measured November 7, 2026. Configuration: [tested local configuration](#tested-local-configuration).

Evidence: `logs/experiments/ngram-aba/20261107T204851Z/`.

### Finding

The original 2.5-3.3% Samsung slowdown did not reproduce in the fresh A/B/A
sequence. Samsung was 0.13-0.39% faster than the mean of the two Kingston
controls for generation and 4K-128K prefill. This is a very small difference,
not a demonstrated practical advantage for either SSD in this workload.

The observations do not support sustained contention from sharing C: with
Windows as the explanation. During the Samsung leg, C: averaged 0.19% busy,
an average queue of 0.0024 and sampled read latency of 0.45 ms. C: was busier
during A1, when the ngram was on D:, but throughput remained similar.

Mean GPU clocks were 2630, 2631 and 2626 MHz across A1/B/A2; mean GPU
temperatures were 70.4, 71.7 and 71.8 C. These measurements do not identify
a specific clock/thermal cause for the earlier difference either.

Caching is a major limitation: A2 read only about 0.18 MiB physically from
the Kingston drive during measured requests, versus 180.77 MiB in A1, while
throughput stayed close. The test therefore describes this warm, repetitive
application workload. It cannot rule out subsecond stalls or differences
with a cold or more diverse ngram working set.

All 24 output texts per leg were identical to A1, as were request bodies and
resolved settings. The full sequence contains 63 measured requests and nine
excluded warmup/calibration requests. Samsung placement and the original
128K + MTP + vision profile were restored successfully.

Sequence: fresh Kingston, Samsung, fresh Kingston. Same binary, 128K + MTP + vision, three trials per workload, same 30-second post-load cooldown. Samsung placement was restored after completion.
All request bodies and resolved settings match across legs; prompt-cache reuse was zero. Windows file cache and Gufo's row cache remained active. No reboot, cache purge, power-profile change or background-service shutdown was performed.

### Median throughput

Rates are tokens/s. B is compared with the mean of the two A medians.

| Workload | A1 Kingston | B Samsung | A2 Kingston | B vs mean A | A2 vs A1 |
|---|---:|---:|---:|---:|---:|
| prose | 34.19 | 34.29 | 34.11 | +0.39% | -0.23% |
| code | 59.62 | 59.89 | 59.74 | +0.36% | +0.21% |
| slovak | 28.83 | 28.87 | 28.83 | +0.13% | +0.01% |
| prefill-0k | 134.01 | 133.13 | 129.22 | +1.15% | -3.57% |
| prefill-4k | 1671.98 | 1674.89 | 1673.46 | +0.13% | +0.09% |
| prefill-32k | 1614.25 | 1618.75 | 1615.34 | +0.25% | +0.07% |
| prefill-128k | 1539.12 | 1543.16 | 1541.03 | +0.20% | +0.12% |

### GPU and paging during measured requests

| Leg | GPU MHz mean | GPU temperature mean/max C | GPU power mean W | Page-read operations (approx.) | Minimum free RAM GiB |
|---|---:|---:|---:|---:|---:|
| A1-Kingston | 2630 | 70.4/87.0 | 113.4 | 89988.0 | 24.7 |
| B-Samsung | 2631 | 71.7/86.0 | 113.4 | 2248.8 | 24.9 |
| A2-Kingston | 2626 | 71.8/85.0 | 112.9 | 631.6 | 24.9 |

### Physical disk activity during measured requests

Read latency is weighted by sampled read-operation counts. Null means no sampled reads, not zero latency. Volumes are estimated by integrating one-second rates over request windows.

| Leg | Physical SSD | Read MiB | Write MiB | Read latency ms | Mean queue | Max sampled mean queue | Mean busy % |
|---|---|---:|---:|---:|---:|---:|---:|
| A1-Kingston | Samsung-C | 809.51 | 1267.24 | 0.183 | 0.0070 | 0.4768 | 0.97 |
| A1-Kingston | Kingston-D | 180.77 | 0.00 | 0.387 | 0.0328 | 6.4388 | 0.29 |
| B-Samsung | Samsung-C | 43.35 | 311.02 | 0.449 | 0.0024 | 0.3750 | 0.19 |
| B-Samsung | Kingston-D | 0.00 | 0.00 | unavailable | 0.0000 | 0.0000 | 0.03 |
| A2-Kingston | Samsung-C | 21.31 | 314.68 | 0.178 | 0.0018 | 0.0871 | 0.18 |
| A2-Kingston | Kingston-D | 0.18 | 0.00 | 1.906 | 0.0001 | 0.0127 | 0.04 |

### Measurement limits

PDH physical-disk counters include all processes and partitions on that SSD. Process IO counters are logical IO, including cached file/device/network operations; they cannot attribute individual physical reads to a process. Top logical-IO processes and per-workload phase data are retained in analysis.json.
Memory Page Reads/sec includes hard faults involving mapped files and executable images as well as pagefile reads. Its totals do not by themselves show pagefile pressure; see Microsoft's counter definitions linked from the protocol.
Telemetry is sampled once per second, so subsecond bursts and boundary attribution have limited resolution. ADLX measurements are driver-reported GPU values; CPU temperature and exact throttling causes were not measured. A/B/A controls some time drift but is not randomized, and the repeated corpus favors caches. These results apply to this warm application workload, not raw NVMe specifications.
The collector and benchmark write small logs to C: in every leg. Loading and cooldown samples are retained but excluded from measured-request summaries. No sensor value is replaced with zero when unsupported.

ADLX SDK commit: `32b5a740d42295c5dfe9026b9f52683da0f3af91`. The helper uses read-only performance APIs. Reproduction: `windows/ssd_crossover.py`, `windows/experiment_telemetry.py`, `windows/Select-NgramDrive.ps1`.

Protocol, sources and interpretation of counters: [NGRAM-SSD-ABA.md](NGRAM-SSD-ABA.md).

<a id="flash-next-windows-baseline"></a>

## Flash-Next / Windows / Gufo 0.31.0-wddm.1: initial suite

Measured November 7, 2026. Ngram storage: Kingston D:.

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

### Generation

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

### Uncached prefill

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

### Evidence and reproduction

Run [common/benchmark.py](../common/benchmark.py); see
[benchmark method](BENCHMARKS.md). Complete prompts, responses, telemetry,
precise per-trial timing and build identity are saved in the ignored local
directory `logs/benchmarks/20261107T192242Z/`.
Its `report.md`, `summary.json` and `trials.json` contain the generated report
and raw rates. `hardware.json` records CPU, driver and executable/patch hashes.
The server remained configured at 131072 tokens after the suite.

<a id="flash-next-windows-ssd-before-after"></a>

## Flash-Next / Windows / Gufo 0.31.0-wddm.1: initial SSD comparison

Measured November 7, 2026. Historical before/after result; the later A/B/A
sequence did not reproduce the generation slowdown.

Follow-up: [fresh Kingston/Samsung/Kingston experiment](BENCHMARKS.md#flash-next-windows-ssd-aba)
did not reproduce the earlier Samsung slowdown. It includes physical disk
queues/latency, paging counters, and GPU clocks/temperature/power.

Only the ngram shard's active storage location changed. C: is Windows-reported Samsung SSD 980 PRO 2TB; D: is KINGSTON OM8TAP42048K1-A00.
The fourth shard's original D: filename is now a Windows symbolic link to the verified C: copy. Other model artifacts remain on D:.

Same executable SHA256, model artifacts, 131072-token context, one session, MTP draft cap seven, resident vision, prefill chunk 4096 and 2 GiB host cache.
Thinking off, temperature zero, seed 42, prompt cache reuse/persistence disabled. Three trials per workload; all rates below are medians.

Validation: all 24 request bodies and token counts match, all prompt-cache counts are zero, and 24/24 output texts are identical. Three calls are excluded calibration/warmup; 21 are measured trials.

### Generation

Each trial generated 768 tokens.

| Workload | Kingston tok/s | Samsung tok/s | Change |
|---|---:|---:|---:|
| English prose | 35.23 | 34.17 | -3.0% |
| Python code | 61.20 | 59.18 | -3.3% |
| Slovak prose | 29.52 | 28.79 | -2.5% |

### Uncached prefill

Each trial generated a 64-token continuation after processing repeated mixed prose/code input.

| Input tokens | Kingston tok/s | Samsung tok/s | Change | Kingston TTFT | Samsung TTFT |
|---:|---:|---:|---:|---:|---:|
| 21 | 133.1 | 132.9 | -0.2% | 0.161 s | 0.161 s |
| 4,230 | 1642.0 | 1677.9 | +2.2% | 2.595 s | 2.539 s |
| 32,654 | 1638.0 | 1620.6 | -1.1% | 20.023 s | 20.228 s |
| 130,523 | 1555.0 | 1544.9 | -0.7% | 84.222 s | 84.764 s |

### Interpretation and limitations

The Samsung placement did not improve performance overall in this workload.
Generation medians were 2.5-3.3% lower. Prefill changed between -1.1% and
+2.2%, with near-128K TTFT increasing by about 0.54 seconds. The ngram shard
remains active on C:, and Gufo is ready with 128K + MTP + vision.

This is a before/after application workload comparison, not a raw NVMe benchmark or a randomized crossover experiment. Gufo's ngram row cache and Windows file cache remain active. Disabling prompt reuse does not disable those caches. Copying, hash verification, model loading and prior requests affect cache state. Small differences can also reflect clocks, thermals and background activity; they cannot be attributed exclusively to the SSD.
The repetitive prefill corpus and 768-token generation samples do not cover every long-context or cache-miss-heavy workload.

### Evidence

- Kingston baseline: `logs\benchmarks\20261107T192242Z/`.
- Samsung run: `logs\benchmarks\flash-next-gufo\20261107T202543Z/`.
- Samsung `storage.json` records the resolved opened-file path on C: and the verified copy hash.
- Samsung `comparison.json` contains precise deltas and comparison checks.
- Runtime startup: `logs/windows/gufo-samsung.stdout.log`.
- Reproduction and placement: [NGRAM-SSD-COMPARISON.md](NGRAM-SSD-COMPARISON.md).

<a id="public-comparison"></a>

## Comparison with public Strix Halo benchmarks

Research date: November 8, 2026. No new inference benchmark was run for this
research. Public pages can change after this snapshot. Local reference values
are the Samsung B medians in the A/B/A record above.

### Finding

Our Windows generation and prefill rates are broadly consistent with published
Strix Halo results for the same named UD-Q4_K_XL quantization. The available
comparisons do not establish a substantial Windows performance deficit, or a
Windows advantage: prompts, runtime revisions, model revisions and measurement
methods differ. The referenced public Gufo runs use Linux; our runs use Windows 11.

### Public generation results

| Source and workload | Public tokens/s | Local reference | Comparability |
|---|---:|---:|---|
| Official Gufo, mixed text, MTP | 35.79-40.54 across tested depths | Prose 34.29 | Different prompts and output lengths |
| Ciru showdown, Gufo, HumanEval/0-9, thinking off | 57.62 | Code 59.89 | Different code prompts and model/runtime revisions |
| Official Gufo, repetitive text, MTP, depth zero | 116.93 | No matched local test | Repetition strongly favors MTP |
| Slovak generation | No comparable result found | 28.87 | No public baseline identified |

[Official Gufo benchmark](https://github.com/gufo-org/gufo/blob/main/docs/models/qwen3.8-flash-next/BENCHMARKS.md):
Strix Halo, 128 GB, UD-Q4_K_XL plus shared-Q8_0 MTP. The historical October 18
table uses Gufo `fec4759d`, greedy generation and thinking off, approximately
2048 prompt / 128 output tokens. Its high repetitive-text rate must not be
treated as an expected general-chat rate. November 4 Nix/ROCm 10.1 controls
also report 62.70 tokens/s for the depth-zero MTP bench workload, and 53.24
for one HTTP client with a different fixed prompt. These are distinct tests.

[Ciru Strix Showdown](https://benchmarks-mu.vercel.app/research/strix-showdown-20261001/):
October 1 report, 262144 configured context; ten HumanEval prompts, thinking
off. Generated code was not correctness-scored. Its
[Gufo protocol lock](https://github.com/ciru-ai/strix-showdown-20261001/blob/main/evidence/sozo/owned-servers/Gufo/he09cardgufooct01/protocol.lock.json)
records runtime `982bffea86fd5568759a420c4808c5b2123161c8`, model revision
`38bb39ee97821de2c9009abb7e93950eec396e66`, draft cap seven and prefill chunk
512. The quantization name matches ours, but the model files are not the same
pinned revision. Do not describe this as a byte-identical model comparison.

Our observed MTP acceptance was approximately 51.7% for prose, 78.6% for code
and 46.0% for Slovak. This helps explain the local workload-dependent rates;
it does not isolate the cause of differences between machines.

### Public prefill results

| Size / cached depth | Local complete uncached prompt, tokens/s | Official Gufo MTP, tokens/s |
|---|---:|---:|
| Approximately 4K | 1674.89 | 1676.83 |
| Approximately 32K | 1618.75 | 1618.63 |
| Approximately 128K | 1543.16 | 1481.19 |

These columns are not the same test. In the official historical table, depth
is an already cached prefix and approximately 2048 new tokens are processed.
Its MTP prefill is the highest measured rate across mixed/repetitive workloads,
including predictor catch-up. Our values are medians for the entire new prompt.
Numerical proximity is descriptive, not proof of equal performance.

The Ciru report separately gives Gufo **1369 tokens/s for cold 32K prefill**,
which is closer to our measurement concept. However, different model/runtime
revisions, chunk sizes and configured contexts still prevent attribution of the
difference to the operating system. See its
[methodology and limitations](https://github.com/ciru-ai/strix-showdown-20261001/blob/main/METHODOLOGY.md).

### Operating systems and next controlled comparison

Our results are Windows 11 results. Public Gufo runs referenced here are Linux
HIP/ROCm runs with Nix-built binaries; the Ciru lock records `/nix/store` and
`/srv/llm` paths. Nix-built does not by itself mean the distribution is NixOS.
The exact distribution is not confirmed by the cited records. Official newer
controls specify ROCm 10.1; do not assume this version for every historical row.

A meaningful Windows/Ubuntu comparison on this hardware should retain our exact
model hashes, engine source revision and patches, prompts, sampling, output
lengths, MTP settings, context capacity and cache policy. Record the platform
runtime, power/clocks/temperature and actual prompt lengths, then repeat trials.
Native Ubuntu GPU inference and performance remain unvalidated in this project.

### Context scope

The local measured capacity is 128K, including completed 130523-token prompts.
The model's native context is 262144 tokens (256K). Its authors describe YaRN
factor 2 for 524288 tokens (512K):
[Qwen model card](https://huggingface.co/Qwen/Qwen3.8-Flash-Next).
The local Gufo source exposes `--enable-yarn` for above-native contexts.
Neither 256K nor 512K capacity, memory fit with MTP/vision, nor retrieval quality
at those lengths has been validated on our Windows setup. No 512K performance
claim follows from these results.

## Recording future results

Add a separate result entry for each tested model/quantization, engine revision,
platform and material setting change, and add it to the result index. Keep
historical values and explain which newer run supersedes an earlier conclusion.
Do not replace old results with a new version's numbers.

Every entry must record the measurement date (and timezone or UTC evidence ID),
hardware, OS/kernel and driver/runtime versions, exact engine version/commit and
patches, model revision/hash manifest, context, sessions, MTP/draft settings,
vision residency, prefill/cache settings, sampling, actual input/output lengths,
trial counts, warmup exclusions, evidence paths and material limitations.
Report CPU/WSL checks separately from native GPU inference. For public sources,
record retrieval and measurement dates separately and preserve methodology
mismatches rather than treating all rates as directly comparable.

Generated per-run reports belong beside raw evidence in `logs/`; publish reviewed
summaries here. SSD experiment procedures remain in
[NGRAM-SSD-COMPARISON.md](NGRAM-SSD-COMPARISON.md) and
[NGRAM-SSD-ABA.md](NGRAM-SSD-ABA.md).

<a id="benchmark-method"></a>

## Benchmark method and reproduction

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

Raw results are ignored by Git. Add reviewed results to this document with a
link to the local evidence. Missing GPU sensors are not treated as zero.
Windows dedicated/shared GPU usage overlaps physical RAM accounting and must
not be added to operating-system RAM usage.
