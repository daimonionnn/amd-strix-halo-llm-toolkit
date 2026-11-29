# Windows to Ubuntu handoff

Objective: run Qwen3.8-Flash-Next on one 128 GiB AMD Strix Halo machine, on
Windows and on native Ubuntu.

## Current state, November 29, 2026

| | Windows 11 | Ubuntu 26.10 |
|---|---|---|
| Default runtime | Official Gufo **v0.37.0** | Native Gufo v0.31.0 |
| Other runtimes | `v0.31.0-wddm` (512K YaRN), `v0.31.0` (32K AR) | v0.37.0 pinned, not built yet |
| Configured default profile | `flash-next-huihui-gufo`, weights **not installed** on Windows | `flash-next-huihui-gufo`, validated at 256K |
| Validated profile | `flash-next-gufo` at 256K + MTP + vision | both profiles |
| Live server | None running at the end of the session | Not checked from Windows |

On Windows, v0.37.0 passed text and image checks, the 128K suite at the same
speed as the patched build (A/B the same day), and a 258,108-token prompt at
256K. Its admission keeps 5.5 GiB of host RAM free, so a 256K load can be
refused when other applications hold memory; one of two attempts was. 512K
stays on the patched build. See
[BENCHMARKS.md](BENCHMARKS.md#flash-next-windows-v037).

The BIOS UMA reservation is now 1 GiB on both systems (Windows sees 126.6 GiB);
the Windows numbers from November 8 below were measured with 64 GiB reserved.

Huihui v2 is installed on Windows and validated at 256K + MTP + vision on v0.37.0
([results](BENCHMARKS.md#huihui-windows-v037)).

Next steps: build and validate v0.37.0
on Ubuntu (`bash linux/build-gufo.sh --native --release v0.37.0`), then select
it in `config/engines/gufo.json`. Both are listed in [TODO.md](../TODO.md).

## November 8, 2026

Latest result: the Windows default is now 256K + MTP + vision. A 512K session
with `--enable-yarn` loaded and completed one uncached 307031-token request:
1496.19 prefill tokens/s, 40.59 decode tokens/s, three exact audit-code checks
passed, and minimum sampled available system RAM 12.80 GiB. Full 512K occupancy
remains untested. See [results](BENCHMARKS.md#flash-next-512k-windows) and
[activation/restore commands](../windows/README.md#512k-context-with-yarn).
The 512K run was a direct engine launch; since November 29 the launcher adds
`--enable-yarn` above 262,144 tokens. The original GPU settings were retained.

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

## Native Ubuntu update: November 8, 2026

Current Linux default and live server: `flash-next-huihui-gufo`, Huihui Flash-Next
abliterated v2 / UD-Q4_K_XL-V2, at 256K + MTP + vision. Six artifact hashes were
verified, and text/image/tool checks plus three greedy AR/MTP parity probes
passed. The shared-Q8_0 predictor comes from the separately pinned original
Unsloth release. The global/Windows default now selects Huihui as well; it was validated on Windows on November 29.
See [HUIHUI.md](HUIHUI.md) for sources, validation, limitations and selection.
The benchmark numbers below describe the original Unsloth model.

Latest benchmark result: the matched Windows 128K MTP suite passed all 21
measured requests, including three 130523-token inputs, with identical request
payloads and no prompt-cache reuse. Ubuntu generation medians were 9.5-15.8%
higher and substantial prefill medians 6.2-7.7% higher than the published
Windows Samsung reference. The exact 307031-token Windows audit also passed
at 512K YaRN capacity: 1626.62 prefill tok/s, 47.92 decode tok/s, 3/3 codes.
The live server is restored to 128K + MTP + vision; the configured Linux default
is now 256K with MTP enabled at the user’s request. The running process was not
restarted for this configuration edit. See [benchmarks and limitations](BENCHMARKS.md#flash-next-ubuntu).
The following paragraphs record earlier native setup stages.

Latest native result: after the user changed BIOS UMA to 1 GiB and rebooted,
Linux reports about 124.45 GiB OS-visible RAM and 120 GiB GTT; kdump reservation
is zero. Gufo loaded the 32K AR profile with vision in about 15 seconds.
Text and image API smoke tests passed. The model and dashboard are running.
MTP and filled/long contexts remain unvalidated. See [UBUNTU.md](UBUNTU.md).
The following paragraphs record the earlier preparation and failed load.

Ubuntu 26.10 / kernel 7.3.0-10-generic now has Ubuntu's ROCm 10.0 packages,
a native build of the pinned Gufo commit (Flash-Next extension), transferred
weights with all six SHA256 checks passing and working Linux dashboard host
telemetry. The first guarded model load hit a 48 GiB host-memory cgroup limit;
no ready API or inference result was obtained.

The user requested a 120 GiB GPU mapping limit. A GRUB drop-in now configures
`ttm.pages_limit=31457280` for the next boot. Live memory remains unchanged:
64 GiB VRAM, 30.72 GiB GTT and 61.43 GiB OS-visible RAM. The user must reduce
the BIOS UMA reservation and reboot manually before retesting; no firmware
changes or reboot have been performed. Start again with 32K AR, then validate
MTP and longer contexts. Full details, package identities, failed-run evidence,
commands and boot rollback: [UBUNTU.md](UBUNTU.md).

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

Native Linux short checks, the matched 128K MTP throughput suite and a 307K
audit at 512K capacity passed. Extended correctness and stability remain
unconfirmed. Windows results
are not Linux results. Do not automatically derive BIOS, kernel or host changes
from the Windows configuration.

## Model transfer to Linux

Use the selected Windows profile to locate the model artifacts. When assembling
the Ubuntu model directory, copy the actual contents of all manifest entries,
including the fourth shard, under their original filenames. Verify them against
the manifest; do not assume Windows drive-letter links work under Linux.
