# Windows to Ubuntu handoff

Status as of November 8, 2026. Objective: run Qwen3.8-Flash-Next on the same
128 GiB AMD Strix Halo hardware, first on Windows, then on Ubuntu.

Latest result: the Windows default is now 256K + MTP + vision. A 512K session
with `--enable-yarn` loaded and completed one uncached 307031-token request:
1496.19 prefill tokens/s, 40.59 decode tokens/s, three exact audit-code checks
passed, and minimum sampled available system RAM 12.80 GiB. Full 512K occupancy
remains untested. See [results](BENCHMARKS.md#flash-next-512k-windows) and
[activation/restore commands](../windows/README.md#512k-context-with-yarn).
The 512K run was a direct engine launch; the PowerShell launcher does not yet
forward YaRN. The original GPU settings were retained.

Earlier 128K short text and image checks passed, including MTP
draft acceptance. The Windows profile selects this binary. Three uncached
130523-token prompts subsequently passed; see [benchmark results](BENCHMARKS.md#flash-next-windows).
See [BUILD-WDDM.md](BUILD-WDDM.md); older failures below are
historical evidence, not the current runtime state.

## Local dashboard

Dashboard: `http://127.0.0.1:18081/`.
Launch with `windows/Start-Dashboard.ps1` or `linux/start-dashboard.sh`.
Metric definitions and usage: [DASHBOARD.md](DASHBOARD.md).
Windows GUI, streaming chat, external Gufo requests and Win32/PDH telemetry
have been validated. Ten shared CPU tests also passed under Ubuntu/WSL.
Linux amdgpu sysfs telemetry and native Gufo GPU inference remain unverified.

## Identity and verified results

- MS-S1 MAX, AMD Ryzen AI Max+ 395, Radeon 8060S (`gfx1151`), 128 GiB RAM.
- Windows build 26200, AMD driver 32.0.32015.7029.
- Gufo v0.31.0, commit `be7bd3be303f6d0f6c24f8ef544d0798b4281684`.
- Windows package with ROCm 10.0.0; release ZIP SHA256 verified.
- UD-Q4_K_XL target and shared-Q8_0 MTP head; revision and hashes are in
  `config/models/qwen3.8-flash-next-ud-q4-k-xl.json` and `models/qwen3.8-flash-next/manifest.json`.
- Weights total 114121223034 bytes including MTP; all five SHA256 hashes verified.
- Windows OS-visible system RAM: approximately 63.6 GiB, consistent with a
  roughly 64 GiB graphics reservation. GPU allocation settings were not changed.
- HIP before loading: 99.74 GiB total and 99.58 GiB free device memory.
- The existing 96 GiB page file was left unchanged.

## Successful Windows run

One session, configured context 32768, prefill chunk 4096, 2 GiB host cache,
MTP disabled. Loading took approximately 30.9 seconds. HIP reported 100561 MiB
used out of 102129 MiB. This is runtime accounting, not the physical weight size.
The original greeting smoke test used Slovak and returned the requested greeting.
The full request took approximately 0.60 seconds and generated only three tokens;
it is not a representative generation throughput benchmark.
Current scripted smoke tests and prompts use English.

Server: 127.0.0.1:18080; port 8080 was already occupied by AgentService.
A 32K capacity was loaded, but a fully populated context has not been tested.
Reorganizing the scripts preserved the active binary and model locations.

Local evidence is excluded from Git; transfer it separately if needed:

- `logs/diagnose.txt`
- `logs/model-verification.txt`
- `logs/gufo-32k-ar.log`
- `logs/smoke-response.json` — historical original test
- `logs/windows/smoke-response.json` — newer shared API check

Historical logs and model responses are preserved as evidence in their original language.

## Unsuccessful Windows attempts

A later 128K + shared-Q8_0 MTP + BF16 vision attempt also failed memory
admission. The vision preparation log reported 903984064 resident bytes and
zero free device heap. A session required 5272146260 bytes (4.9 GiB), with
zero capacity available. The working 32K AR server was restored using explicit
per-launch overrides; requested profile settings remain enabled. Gufo
auto-discovered the downloaded projector, so vision is active. The live image
test correctly identified a red square and a blue circle.
Logs: `logs/windows/gufo-vision.stdout.log` and `gufo-vision.stderr.log`.
The restart helper's port-release race was fixed by waiting for process exit;
the helper can also start when no Gufo server is running.

MTP + 32K failed session admission after loading weights. A session required
approximately 1.1 GiB; computed available capacity was zero.
The cause was not definitively isolated between memory pressure and runtime accounting.
AR without MTP loaded with 32K. An 8K AR attempt loaded but encountered the port 8080 conflict.
Increasing VGM to 96 GB and retesting MTP remains a proposed experiment, not a verified fix.
Subsequent source review found a documented Windows HIP double-counting issue
and a WDDM-based fix in a separate Windows fork. See [MEMORY.md](MEMORY.md).
The physical fit of 128K + MTP + vision remains unresolved; do not equate the
original admission rejection with physical RAM exhaustion.

## Continue on Ubuntu

1. Open this project, read `linux/README.md` and collect host diagnostics.
2. Record Ubuntu, kernel, GPU driver, BIOS/UMA settings and memory.
3. Run shared CPU tests. Transfer GGUF weights and verify their SHA256 hashes.
4. Build pinned Gufo with the Nix script or implement the documented native ROCm workflow.
5. Run `gufo diagnose`, then the same 32K AR profile and shared API check.
6. Measure memory before/after loading, then try MTP, 128K and 256K.
7. Add tests for filled contexts, multiple turns, cache reuse, thinking, tool calls
   and memory pressure as needed for the actual workload.
8. Record successes and failures with model, Gufo, runtime and hardware identities.

Native Linux GPU correctness and performance remain unconfirmed. Windows results
are not Linux results. Do not automatically derive BIOS, kernel or host changes
from the Windows configuration.

## Windows ngram storage placement

The Windows Flash-Next fourth shard now resides on C: (Samsung 980 PRO), with
a native Windows file symbolic link at its original D: path. The original
copy is retained with a `.kingston-backup` suffix. Other artifacts remain on D:.
When assembling the Ubuntu model directory, include the actual fourth-shard
contents from C: or the retained D: backup under the manifest's original name;
do not assume the Windows drive-letter link works under Linux.
