# Ngram Kingston/Samsung/Kingston protocol

This follow-up tests whether sharing the Samsung OS drive explains the small
throughput differences in the first SSD comparison. It is a warm application
workload experiment, not a maximum-bandwidth SSD benchmark.

## Sequence

1. A1: Kingston ngram file, fresh Gufo process, 30-second cooldown, full suite.
2. B: Samsung ngram file, fresh Gufo process, 30-second cooldown, full suite.
3. A2: Kingston ngram file, fresh Gufo process, 30-second cooldown, full suite.
4. Restore Samsung placement and start the original working profile.

Each suite has three 768-token generation trials per language/workload and
three prefill trials at approximately 0K, 4K, 32K and 128K input tokens. The
prompts, sampling, output caps and engine settings are identical across legs.
Only the ngram's active file changes. The runtime executable is not rebuilt.

The Gufo row cache resets with each fresh process. The Windows file cache is
left under normal OS management. No reboot, standby-list purge, driver change,
power-profile change or background-service shutdown is performed.

## File switching without elevation

The existing Samsung symbolic link is renamed temporarily to `.samsung-link`.
A normal NTFS hard link at the original shard filename points to the retained
Kingston `.kingston-backup` file. To select Samsung again, remove only the
temporary hard-link directory entry and rename the preserved symlink back.
No new symbolic link is created, and neither artifact's data is deleted.
The helper requires Gufo to be stopped and verifies the opened file's final
drive using `GetFinalPathNameByHandle` after each switch.

## Measurements

`windows/experiment_telemetry.py` records these once per second:

- Physical disk C:/F: (Samsung, disk 0) and D:/G: (Kingston, disk 1): reads,
  writes, bytes/s, IOPS, average read/write latency, current/average queue,
  and idle time. Counters cover every partition/process on each physical SSD.
- Memory page-read operations, pages input/output and available RAM.
- Highest logical process-I/O rates and PIDs, including Gufo. These counters
  can include cached file/device/network operations and are not per-disk
  attribution. ETW physical-I/O attribution is not collected.
- Driver-reported GPU clock, temperature and power through read-only ADLX
  performance APIs, plus PDH utilization and CPU performance percentage.
- Experiment stage and current server slots/phase through the dashboard.

Unsupported sensors remain unavailable. The collector probe verified that all
requested PDH counters and the three ADLX values are available on this host.
The pagefile remains the existing 96 GiB `C:\pagefile.sys`.
`Memory\Page Reads/sec` also includes hard faults involving mapped files and
executable images; it is not a pagefile-only counter and does not by itself
prove memory pressure. See [Microsoft's counter definitions](https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/how-to-determine-the-appropriate-page-file-size-for-64-bit-versions-of-windows#performance-counters).

Benchmark rows include request start/completion timestamps. Client wall time
now uses the actual HTTP completion timestamp rather than the one-second
progress-polling boundary. Server prefill/decode/TTFT timers are unchanged.
The analyzer integrates one-second counter rates over measured request windows
and also saves per-workload prefill/decode phase summaries. Subsecond bursts
and boundary attribution remain limited by that sampling interval.

## Reproduction and sources

```powershell
.\windows\Build-AdlxMetrics.ps1
.\runtime\uv\uv.exe run --no-project --python 3.12 python windows/ssd_crossover.py
# After completion, use the experiment directory printed by the runner:
.\runtime\uv\uv.exe run --no-project --python 3.12 python windows/analyze_ssd_crossover.py <experiment-directory>
```

The analyzer writes `analysis.json` and `report.md` inside the experiment
directory. Publish reviewed results in [BENCHMARKS.md](BENCHMARKS.md), including
the tested configuration and date; rerunning analysis does not rewrite that document.

The runner uses the installed Visual Studio tools only to build the optional
metrics helper. It does not change GPU settings. The helper loads the installed
`amdadlx64.dll` and uses AMD SDK commit
`32b5a740d42295c5dfe9026b9f52683da0f3af91`. The SDK license and helper build hash
are preserved under `runtime/adlx-metrics/`.

- [AMD ADLX source, pinned revision](https://github.com/GPUOpen-LibrariesAndSDKs/ADLX/tree/32b5a740d42295c5dfe9026b9f52683da0f3af91).
- [AMD GPU performance-metrics sample](https://gpuopen.com/manuals/adlx/programming-with-adlx/adlx-samples/cplus-samples/perfallmetrics/).
- [Microsoft disk/per-process performance counters](https://learn.microsoft.com/en-us/troubleshoot/windows-server/performance/troubleshoot-performance-problems-in-windows).

Raw state, server logs and telemetry are kept in
`logs/experiments/ngram-aba/<UTC timestamp>/`. The per-leg `run.json` points to
the ordinary benchmark request/response artifacts. Previous experiments and
the original model copies are preserved.
