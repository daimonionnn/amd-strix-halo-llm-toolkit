# Halo: chat and global Gufo monitoring

**GUI: http://127.0.0.1:18081/** · Gufo API: **http://127.0.0.1:18080/v1**.
The dashboard uses Python's standard library and local HTML/CSS/JS. It needs no
Node server, cloud account, build step or online assets. It does not reload the model.

Select a named model/engine profile with `Start-Dashboard.ps1 -Profile <key>`
or `linux/start-dashboard.sh --profile <key>`. The live model and selected
engine/profile are shown in the UI. Gufo monitoring is currently implemented;
additional engines need their own telemetry adapter. See [architecture](ARCHITECTURE.md).

## Startup

Windows, from the project root:

```powershell
.\windows\Start-Dashboard.ps1
.\windows\Stop-Dashboard.ps1
```

Startup opens the default browser and runs the GUI in the background.
`-NoBrowser` suppresses browser opening. Stopping the GUI leaves Gufo running.
Use `-Port` and `-ServerPort` to override ports (`-GufoPort` is a compatibility
alias); the default server port comes from the selected profile.

Ubuntu:

```bash
bash linux/start-dashboard.sh
# Run without opening a browser:
python3 common/dashboard.py --port 18081 --gufo-port 18080
```

The Linux GUI runs in the foreground; stop with Ctrl+C. Repeating startup
opens the existing dashboard when its profile and upstream match. A port used
by another service or a different dashboard configuration produces a short
error; select another `--port`. Explicit `--log-file` options also require a
new instance rather than silently reusing an existing monitor.
Native Linux GPU telemetry has not yet been validated on this hardware.

## All clients, including Hermes

The GUI reads global `/metrics`, `/slots` and `/props` approximately once per second.
Hermes continues using the existing Gufo API on port 18080; its requests do not
need to pass through the dashboard. Client application names are not identified;
activity rows show the server's request IDs.

- **Prefill and TG cards:** Gufo's latest nonzero rate from a finished request.
  This remains visible while idle. It can include a cancelled request; very short
  or cancelled responses are not representative throughput benchmarks.
- **Charts and live tok/s:** changes in global token counters divided by the
  monitoring interval. A short prefill may be averaged within one interval;
  this is not the precise speed of the prefill phase itself.
- **Context:** loaded capacity from `/props`, plus prompt and generated tokens
  in active `/slots`. Gufo excludes retained cache entries from this utilization.
- **TTFT and history:** finished requests from structured local logs. The monitor
  keeps 30 records in memory; the table shows six. It does not read prompt content.

New launchers write to `logs/<platform>/<profile>/<engine>.log`.
The Windows monitor also reads the original `logs/gufo-32k-ar.log`.
For a separately managed Gufo process, pass its log explicitly:

```bash
python3 common/dashboard.py --log-file /path/to/gufo.log
```

Without logs, global metrics still work but detailed history and TTFT are unavailable.
History is not a guaranteed complete audit. Endpoints are separate snapshots,
so values can differ briefly during phase transitions. Counter resets on restart
are not interpreted as negative throughput.

## Hardware

Windows CPU/RAM use Win32 `GetSystemTimes`, `GlobalMemoryStatusEx` and installed
physical memory. GPU readings use English PDH counters, without spawning PowerShell
once per second. Process utilization is summed within each GPU engine, then the
busiest engine is shown. Different engines are not added beyond 100%.
Dedicated/shared memory is driver accounting across GPU processes, not just model weights.

Linux CPU/RAM use `/proc/stat` and `/proc/meminfo`. GPU uses the first AMD card's
`gpu_busy_percent`, `mem_info_vram_used` and `mem_info_gtt_used` sysfs files when
available. Missing sensors are shown as unavailable rather than zero utilization.

UMA readings overlap. Windows OS-visible RAM excludes the graphics reservation;
shared GPU memory may be included in system values. Do not add RAM and GPU
readings together to estimate physical memory use.

## Chat and settings

The attachment button supports up to two PNG/JPEG images when the running
server reports vision support. See [VISION.md](VISION.md) for activation,
memory status, image limits and the live image test.

Chat streams both response text and reasoning, with final prefill/TG/token statistics.
Stop cancels only the GUI chat request, not Hermes requests. Gufo applies its
normal client-disconnection handling.

Temperature, top-p, top-k, output limit and thinking apply only to GUI chat.
The output limit includes reasoning tokens. Context, session count and MTP are
read-only here; change them in the profile before restarting Gufo.

Conversation and settings are stored in this browser's localStorage.
Conversation history belongs to the browser; clear it when starting a separate
conversation with another model if the previous messages should not be reused.
Clearing chat removes the local conversation. Other browsers or profiles have
separate histories. User-entered messages and historical model output retain
their original language; project interface text and default prompts use English.

## Verification

```powershell
.\runtime\uv\uv.exe run --no-project --python 3.12 python -m unittest discover -s tests -v
.\runtime\uv\uv.exe run --no-project --python 3.12 --with playwright python tests/browser_dashboard.py
```

Playwright is an optional test dependency only. The runner uses installed Chrome
or Edge, or `DASHBOARD_BROWSER`. It requires running Gufo and GUI services and
sends real short requests. It checks chat, streamed timings, external activity,
cancellation and mobile layout. Results and screenshots go to `logs/<platform>/`,
which is excluded from Git.

Metric contract: [Gufo v0.31.0 metrics](https://github.com/gufo-org/gufo/blob/v0.31.0/docs/SERVER.md#metrics)
and [v0.37.0 metrics](https://github.com/gufo-org/gufo/blob/v0.37.0/docs/server.md#metrics). On 2026-11-29 the
dashboard read v0.37.0's `/metrics`, `/slots`, `/props` and request log lines unchanged.
