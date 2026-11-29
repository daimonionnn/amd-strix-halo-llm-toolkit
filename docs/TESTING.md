# Testing

The later Huihui v2 installation passed native 256K AR/MTP loading, API and
image smoke checks, a required tool call and three greedy AR/MTP parity probes.
The current CPU suite has 20 tests: 19 passed and Windows resolver parity was
skipped on Linux. See [Huihui validation and limitations](HUIHUI.md).

Latest native Ubuntu result: text/image checks at 128K MTP, all 21 measured
Windows-matched benchmark requests (including three 130523-token inputs), and
the exact 307031-token Windows audit at 512K YaRN capacity passed. All three
audit codes matched. See [results and comparison limitations](BENCHMARKS.md#flash-next-ubuntu).
Full 512K input and extended stability remain untested.

The CPU suite passed 17 tests on Windows and 16 on Ubuntu/WSL, with the
Windows resolver test skipped on WSL. Telemetry analyzer tests cover clipped
counter intervals, I/O-weighted latency and unavailable-value handling.

Latest Windows result: the local WDDM build passed text/image checks with
128K + MTP + vision and then completed three uncached 130523-token prompts.
See [benchmark results](BENCHMARKS.md#flash-next-windows) and
[benchmark method](BENCHMARKS.md). Earlier failed attempts below are historical.

Vision preparation adds an eleventh CPU test covering multimodal input
validation; all 11 pass on Windows. The projector hash and launcher argument
were verified. The live image test passed on the Windows 32K AR server;
128K + MTP + vision failed memory admission. See [VISION.md](VISION.md).

The dashboard extension passed all **10 CPU tests** on Windows and Ubuntu/WSL.
A real browser verified chat, streamed timings, global activity from a separate
direct Gufo request, preservation of partial text on cancellation, and termination
of that upstream request. Mobile layout had no horizontal overflow or JavaScript errors.
Windows CPU/RAM/GPU telemetry was validated on this machine; native Linux GPU
telemetry remains unverified. See [DASHBOARD.md](DASHBOARD.md).

The initial reorganization on November 7, 2026 passed five CPU tests on Windows
(Python 3.12) and Ubuntu/WSL, PowerShell/Bash syntax checks, a Linux launch dry run,
Windows path resolution from another working directory and the original greeting
API check. Native Linux GPU building and inference were not performed.

## Shared CPU tests

These tests require neither Gufo, a GPU nor downloaded weights:

```bash
python3 -m unittest discover -s tests -v
```

On Windows, use Python 3.10+ or the local uv runtime:

```powershell
.\runtime\uv\uv.exe run --no-project --python 3.12 python -m unittest discover -s tests -v
```

Coverage includes missing/truncated weights, same-size corruption, paths containing
spaces, MTP selection, pinned artifact identity, empty API responses, wrong model
identity, global counters and resets, offline telemetry, request validation,
stream forwarding, log parsing and local HTTP boundaries.
The local HTTP fixtures do not use a GPU or evaluate model quality.

## Live API check

```powershell
.\windows\Test-Model.ps1
```

```bash
bash linux/test-api.sh
```

Checks `/ready`, `/v1/models` and a short English Chat Completions request with
thinking disabled. Saves the full response, elapsed time, platform, Gufo version
and model revision to `logs/<platform>/<profile>/smoke-response.json`.
This is a functional check, not a model quality or stability benchmark.

The profile refactor passes 15 CPU tests on Windows and 14 on Ubuntu/WSL
(the Windows/PowerShell resolver parity test is skipped there). Tests cover
independent model profiles, platform overrides, text-only artifacts, invalid
keys and unsupported adapters. Windows and Linux dry runs retain the tested
defaults. Live browser chat, external-client monitoring, cancellation and
mobile layout passed after the dashboard became profile-aware. Linux GPU
inference remains unvalidated.

## Browser integration

See [dashboard testing](DASHBOARD.md#verification) for the optional Playwright
runner, required local services, browser selection and screenshot locations.

## Performance comparisons

Keep prompts, quantization, context, session count, thinking mode, sampling and
power/thermal conditions consistent. Measure cold prefill, cached prefill and
decode separately. Record AR/MTP mode and accepted draft tokens.
Filled long contexts and extended stability runs remain future work.
