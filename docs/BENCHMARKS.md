# Benchmarks

The Windows/Ubuntu controlled comparisons describe the original Unsloth model.
The Huihui section is a separate single-pass orientation run, not a repeated
comparison benchmark.

Latest measured results are listed first, followed by public comparisons and
reproduction instructions. Dates and exact versions belong in each result entry;
future models, engine revisions and Ubuntu runs can be added to this document.

| Model / quantization | Engine | OS | Measured date | Result |
|---|---|---|---|---|
| Huihui Flash-Next v2 UD-Q4_K_XL-V2 | Gufo v0.31.0 native | Ubuntu 26.10 | 2026-11-08 | [Single-pass speed check](#huihui-single-pass) |
| Qwen3.8-Flash-Next UD-Q4_K_XL | Gufo v0.31.0 native | Ubuntu 26.10 | 2026-11-08 | [512K configuration, exact 307K replay](#flash-next-512k-ubuntu) |
| Qwen3.8-Flash-Next UD-Q4_K_XL | Gufo v0.31.0 native | Ubuntu 26.10 | 2026-11-08 | [Matched 128K MTP replay](#flash-next-ubuntu) |
| Qwen3.8-Flash-Next UD-Q4_K_XL | Gufo 0.31.0-wddm.1 | Windows 11 | 2026-11-08 | [512K configuration, 307K input](#flash-next-512k-windows) |
| Qwen3.8-Flash-Next UD-Q4_K_XL | Gufo 0.31.0-wddm.1 | Windows 11 | 2026-11-08 | [Samsung run](#flash-next-windows) |

<a id="huihui-single-pass"></a>

## Huihui v2 / Ubuntu / single-pass speed check

Measured November 8, 2026, at the user's request for an orientation run only.
The already running Huihui UD-Q4_K_XL-V2 profile used 262144 context tokens,
MTP draft cap seven, resident vision, one session, prefill chunk 4096 and a
2 GiB host cache. The unchanged benchmark script ran with `--repeats 1`:
**one measured request per workload**, plus three warmup/calibration calls.
No additional 512K audit or repeated speed tests were performed.

Generation rows report decode rate; prefill rows report whole-input processing
rate. Each value is a single observation, not a multi-trial median.

| Workload | Input tokens | Output tokens | Rate (tokens/s) |
|---|---:|---:|---:|
| prose | 54 | 768 | 40.48 |
| code | 83 | 768 | 70.81 |
| slovak | 70 | 768 | 33.10 |
| prefill-0k | 21 | 64 | 177.68 |
| prefill-4k | 4230 | 64 | 1845.78 |
| prefill-32k | 32654 | 64 | 1845.44 |
| prefill-128k | 130523 | 64 | 1731.41 |

All seven measured requests completed and reported zero cached prompt tokens.
The 130523-token input completed within the loaded 256K capacity; this does
not validate a full 256K input. Sampling was greedy, seed 42, thinking off;
generation output cap was 768 and prefill output cap 64. Prompts match the
original suite, but the model and loaded context differ from the earlier
128K Unsloth measurements. These numbers indicate similar throughput on this
host, not a controlled quality comparison or a statistically established
performance difference. No model reload was needed for this run.

Reproduction:

```bash
python3 common/benchmark.py --profile flash-next-huihui-gufo --repeats 1 --prefill-sizes 0 4096 32768 130560
```

Evidence: `logs/benchmarks/flash-next-huihui-gufo/20261108T184637Z/` contains all
requests, responses, live configuration, per-request telemetry and timings.

<a id="flash-next-512k-ubuntu"></a>

## Flash-Next / Ubuntu / 512K YaRN / exact 307K Windows request

Measured **November 8, 2026, 18:44-18:48 CET**, after the matched 128K suite.
The same native binary loaded a 524288-token session with `--enable-yarn`,
MTP draft cap seven, resident vision, prefill chunk 4096 and a 2 GiB host cache.
The server passed its short text check and received a 30-second cooldown.
The original Windows `request.json` was replayed unchanged; file-byte identity
and SHA256 were recorded. Thinking was off, temperature zero, seed 42 and the
output cap 512. Both runs processed exactly 307031 uncached input tokens.

| Measurement | Windows | Ubuntu |
|---|---:|---:|
| Prefill tokens/s | 1496.19 | 1626.62 |
| Prefill duration | 205.209 s | 188.754 s |
| Server TTFT | 206.116 s | 188.800 s |
| Decode tokens/s | 40.59 | 47.92 |
| Output tokens | 249 | 243 |
| Exact audit codes | 3/3 | 3/3 |
| Accepted/proposed MTP drafts | 153/225 | 150/223 |
| Minimum sampled available system RAM | 12.80 GiB | 20.41 GiB |

Ubuntu's prefill rate was **8.7% higher** and decode rate **18.0% higher** in
this single synthetic trial. The output was valid JSON, all three codes matched
(including the code beyond native 256K), and `finish_reason` was `stop`.
Continuations and output lengths differ, and the configuration caveats in the
[128K comparison](#flash-next-ubuntu) apply. Client wall time was sampled with
up to two seconds of polling granularity; precise phase timings above come
from Gufo. A complete 512K input and general long-document quality remain untested.

Evidence: `logs/experiments/linux-above-256k/20261108T174430Z/` contains exact
requests/responses, commands, startup logs, live properties, two-second host
samples, audit checks and `comparison-windows.json`. The server was restored
to 131072 tokens with MTP and vision afterward and passed the API smoke test.
At benchmark time the configured Linux default was 32K AR. It was subsequently
changed to 256K with MTP enabled at the user’s request; the live process remains 128K MTP.

<a id="flash-next-ubuntu"></a>

## Flash-Next / Ubuntu 26.10 / matched Windows benchmark replay

Measured **November 8, 2026, 18:36-18:44 CET**, on the same 128 GiB Strix Halo
host. Native Gufo v0.31.0 uses the same pinned upstream commit and model
artifacts as the Windows reference, with the explicit Flash-Next extension.
Ubuntu's ROCm 10.0 packages report HIP 7.15.0 and Clang 23.0.0rocm7.14;
Windows used its local WDDM build and bundled TheRock runtime. Native binary
provenance: [build manifest](../config/builds/gufo-linux-native.json).

Both runs loaded 131072 context tokens, one session, MTP with draft cap seven,
resident vision, prefill chunk 4096 and a 2 GiB host cache. Thinking was off,
temperature zero and seed 42. The native server passed text and image checks
before a 30-second cooldown. The unchanged shared benchmark script ran three
trials per workload: 768 output tokens for generation and 64 for prefill.

All **21 measured requests completed**, including three 130523-token inputs.
All reported zero cached prompt tokens. All **24 JSON request payloads**,
including warmup and calibration, were compared against the original Windows
artifacts and matched exactly. The Windows reference is the published Samsung
run `20261108T135042Z` below. Rates are medians of three trials; generation rows
show decode rates and prefill rows show whole-input prefill rates.

| Workload | Windows tok/s | Ubuntu tok/s | Change |
|---|---:|---:|---:|
| prose | 35.48 | 40.61 | +14.5% |
| code | 61.97 | 71.74 | +15.8% |
| slovak | 29.83 | 32.68 | +9.5% |
| prefill-0k | 137.62 | 177.70 | +29.1% |
| prefill-4k | 1717.70 | 1850.56 | +7.7% |
| prefill-32k | 1714.53 | 1820.02 | +6.2% |
| prefill-128k | 1623.27 | 1733.60 | +6.8% |

Actual input lengths match Windows: 54/83/70 tokens for generation,
21/4230/32654/130523 for prefill. The near-0K result is dominated by fixed
overhead. For substantial prefill workloads Ubuntu was 6.2-7.7% faster;
generation was 9.5-15.8% faster in this configuration comparison.
Minimum sampled available system RAM across the measured requests was
**30.27 GiB**. Do not add GPU accounting to OS RAM use.

This does not isolate an operating-system effect. The platform builds, runtime
libraries, memory arrangements and clock/power behavior differ. Linux has
1 GiB BIOS UMA, a 120 GiB GTT cap and no kdump reservation, with all weights
on the Samsung 980 PRO. Windows used its previous 64 GiB reservation, WDDM
budgeting and split storage placement. Although requests and output caps match,
greedy generated continuations differ across the builds, so MTP acceptance and
output content also affect throughput. No CPU/GPU power settings were changed
for the replay. The observed Linux CPU governor was `performance`.

Evidence (ignored by Git):
`logs/benchmarks/flash-next-gufo/20261108T173627Z/` contains requests, responses,
trial timings, live properties, `windows-request-parity.json` and
`comparison-windows.json`. Original Windows artifacts were copied from the
read-only-mounted Kingston disk into `logs/windows-reference/`.
`logs/linux/comparison-128k/` contains startup, smoke tests and host settings.
Supplemental GPU temperature/power/frequency samples began after the early
generation requests; they are not a full-suite sensor aggregate.

<a id="flash-next-512k-windows"></a>

## Flash-Next / Windows / 512K with YaRN

Measured **November 8, 2026, 16:39-16:43 CET** on the same
128 GiB Strix Halo host and pinned model/runtime described below. The local
Gufo `0.31.0-wddm.1` build loaded a **524288-token session** with `--enable-yarn`,
shared-Q8_0 MTP (draft cap seven), resident BF16 vision, prefill chunk 4096,
and a 2 GiB host cache. Loading took 63.114 seconds. The profile default remains
**262144 tokens (256K)**; 512K was a per-launch override. All artifacts used
`C:\Models\Qwen3.8-Flash-Next`. GPU allocation settings were unchanged.

One uncached request contained 950 repeated engineering-notes/Python blocks
and three unique audit records near the beginning, middle, and end. The final
record was placed around token 291K, beyond the model's native 262144-token
context. The prompt requested the three exact codes plus an English summary
as JSON. Thinking was disabled, temperature was zero, seed was 42, and the
output cap was 512 tokens. Prompt reuse and persistence were disabled.

| Measurement | Result |
|---|---:|
| Actual input tokens | 307031 |
| Cached prompt tokens | 0 |
| Output tokens | 249 |
| Prefill rate, entire input | 1496.19 tokens/s |
| Prefill duration | 205.209 s |
| Server time to first token | 206.116 s |
| Decode rate | 40.59 tokens/s |
| Client wall time | 213.719 s |
| Minimum sampled available system RAM | 12.80 GiB |
| Exact audit-code checks | 3/3 passed |
| Accepted/proposed MTP draft tokens | 153/225 (68.0%) |

The request completed normally (`finish_reason: stop`), returned valid JSON,
and recovered all three exact codes, including the one beyond 256K. The server
remained ready afterward. The prefill rate covers the whole 307031-token input;
it is not a separate measurement of only the portion above 256K. This is one
synthetic trial, not a median or a general long-document accuracy score.
**A fully populated 512K context has not been tested.** Available system RAM
is an OS measurement; do not add dedicated/shared GPU counters to RAM usage.

Activation and return-to-default commands:
[Windows 512K instructions](../windows/README.md#512k-context-with-yarn).

Evidence (ignored by Git):
`logs/experiments/context-512k/20261108T163618/` contains the launch command,
startup logs and short text check;
`logs/experiments/above-256k/20261108T153945Z/` contains `request.json`,
`response.json`, `method.json`, `result.json`, before/after properties and
two-second host/slot samples in `telemetry.jsonl`. Raw files remain local.

## Tested local configuration

Configuration used for the latest Samsung run below. The existing GPU
reservation, driver and 96 GiB page file were retained.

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

<a id="flash-next-windows"></a>

## Flash-Next / Windows / Gufo 0.31.0-wddm.1

Measured **November 8, 2026, 14:50-14:59 CET**.
The ngram shard was verified to resolve to the **Samsung 980 PRO 2TB, C:**;
other model artifacts remained on D:. Gufo was freshly launched and given a
30-second post-load cooldown. The user reported Samsung Performance Optimization
enabled; its exact utility mode was not independently verified.

### Throughput

Rates are medians of three trials. Generation produced 768 output tokens per
trial; prefill cases produced 64. All 21 measured requests completed, including
three 130523-token inputs. Three warmup/calibration calls are excluded.
Every request reported zero cached prompt tokens.

| Workload | Actual input tokens | Tokens/s |
|---|---:|---:|
| English prose TG | 54 | 35.48 |
| Python code TG | 83 | 61.97 |
| Slovak prose TG | 70 | 29.83 |
| Prefill near 0K | 21 | 137.62 |
| Prefill near 4K | 4230 | 1717.70 |
| Prefill near 32K | 32654 | 1714.53 |
| Prefill near 128K | 130523 | 1623.27 |

The 0K rate is dominated by fixed overhead. Larger prompts repeat synthetic
engineering notes/Python code; this validates throughput and capacity, not
long-document retrieval accuracy or task correctness. Windows file caching and
Gufo row caching remained active. Mean GPU clock was 2627 MHz, mean/max GPU
temperature 70.6/85 C, mean driver-reported power 112.7 W and minimum available
RAM 21.4 GiB. C: averaged 0.63% busy; this includes other processes.

A 2 TB KINGSTON OM8TAP42048K1-A00 NVMe SSD was also tested for ngram storage;
there was no practical throughput difference in this workload. Samsung remains
the standard placement.

Evidence (ignored by Git):
`logs/benchmarks/flash-next-gufo/20261108T135042Z/` contains requests, responses,
per-trial timings and resolved configuration;
`logs/experiments/samsung-optimization/20261108T134930Z/` contains storage,
hardware/build verification and telemetry. No speed benefit is attributed to
the Samsung optimization setting by this measurement.

<a id="public-comparison"></a>

## Comparison with public Strix Halo benchmarks

Research date: November 8, 2026. No new inference benchmark was run for this
research. Public pages can change after this snapshot. Local reference values
are the latest Samsung medians listed above.

### Finding

Our Windows generation and prefill rates are broadly consistent with published
Strix Halo results for the same named UD-Q4_K_XL quantization. The available
comparisons do not establish a substantial Windows performance deficit, or a
Windows advantage: prompts, runtime revisions, model revisions and measurement
methods differ. The referenced public Gufo runs use Linux; our runs use Windows 11.

### Public generation results

| Source and workload | Public tokens/s | Local reference | Comparability |
|---|---:|---:|---|
| Official Gufo, mixed text, MTP | 35.79-40.54 across tested depths | Prose 35.48 | Different prompts and output lengths |
| Ciru showdown, Gufo, HumanEval/0-9, thinking off | 57.62 | Code 61.97 | Different code prompts and model/runtime revisions |
| Official Gufo, repetitive text, MTP, depth zero | 116.93 | No matched local test | Repetition strongly favors MTP |
| Slovak generation | No comparable result found | 29.83 | No public baseline identified |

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
| Approximately 4K | 1717.70 | 1676.83 |
| Approximately 32K | 1714.53 | 1618.63 |
| Approximately 128K | 1623.27 | 1481.19 |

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
Native Ubuntu inference and the matched performance replay have since passed;
see the [Ubuntu results](#flash-next-ubuntu).

### Context scope

The historical suite above measured 128K, including completed 130523-token prompts.
The model's native context is 262144 tokens (256K). Its authors describe YaRN
factor 2 for 524288 tokens (512K):
[Qwen model card](https://huggingface.co/Qwen/Qwen3.8-Flash-Next).
The local Gufo source exposes `--enable-yarn` for above-native contexts.
Subsequent Windows checks loaded both 256K and 512K with MTP/vision. The
[512K-configured run](#flash-next-512k-windows) completed one 307031-token
request with three exact retrieval checks. Full 512K occupancy and general
retrieval quality at that length remain unvalidated.

## Adding results

For each new model, engine revision or OS, record the date, hardware, exact
model revision/hash manifest, engine commit/patches, OS/driver/runtime, settings,
actual token counts, repetitions and evidence path. Separate native GPU tests
from CPU/WSL checks. Keep generated reports/raw evidence in `logs/` and publish
concise reviewed summaries here.

<a id="benchmark-method"></a>

## Benchmark method and reproduction

Select a run profile with `--profile <key>`. New runs are stored under
`logs/benchmarks/<profile>/<UTC timestamp>/` and record the resolved model and
engine configuration plus actual server properties. Defaults adapt to the
loaded context; use `--prefill-sizes 0 4096 16384` to choose approximate input
sizes explicitly. Gufo timing extraction is currently implemented.

Run the suite against an idle Gufo server. The current Windows profile defaults
to 262144 tokens; the standard suite still tops out near 128K. Smaller loaded
contexts receive a shorter default prefill suite:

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
