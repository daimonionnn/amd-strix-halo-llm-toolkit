# Windows 11

Tested on MS-S1 MAX, Ryzen AI Max+ 395, Radeon 8060S and 128 GiB RAM.
Gufo v0.31.0 with bundled ROCm 10.0.0; PowerShell 7.

The selected runtime is now the local `0.31.0-wddm.1` build. It successfully
loaded 128K + MTP + vision and passed text/image checks with unchanged
GPU settings. Three uncached 130523-token prompts subsequently passed;
see [benchmark results](../docs/BENCHMARKS.md#flash-next-windows-baseline). The original build
is preserved. See [BUILD-WDDM.md](../docs/BUILD-WDDM.md).

Chat and global monitoring, including external requests:

```powershell
.\windows\Start-Dashboard.ps1
# Stop only the dashboard; Gufo keeps running:
.\windows\Stop-Dashboard.ps1
```

Opens `http://127.0.0.1:18081/`. See the [dashboard guide](../docs/DASHBOARD.md).

Run these commands from the project root for a new installation:

```powershell
.\windows\Install-Gufo.ps1
.\windows\Download-Model.ps1
.\windows\Verify-Model.ps1 -Sha256
.\windows\Start-Gufo.ps1
```

The runtime and all weights are already installed on this machine.
Moving the scripts does not require reinstalling or downloading them again.
Stop the existing server before starting another instance.

```powershell
.\windows\Test-Gufo.ps1
.\windows\Stop-Gufo.ps1
.\windows\Start-Gufo.ps1 -Context 32768
```

Defaults are selected in [config/defaults.json](../config/defaults.json).
The current [run profile](../config/profiles/flash-next-gufo.json) contains
common settings and Windows/Linux overrides. Set `platforms.windows.context`
to change the Windows default; it is currently `131072` (128K).
The selected profile also has `mtp: true`, `draft_tokens: 7` and `vision: true`.
These are requested launcher settings; successful runtime activation must be verified.
Both `Start-Gufo.ps1` and `Enable-Vision.ps1` read this value. Override it for
one launch with `Start-Gufo.ps1 -Context 131072`. Changes require a Gufo restart.
Engine binaries and provenance are in `config/engines/gufo.json`; model identity
is in `config/models/qwen3.8-flash-next-ud-q4-k-xl.json`.
Generic entry points are `Start-Model.ps1`, `Stop-Model.ps1` and `Test-Model.ps1`,
all accepting `-Profile`. See [architecture](../docs/ARCHITECTURE.md).
Weights remain in `D:\Models\Qwen3.8-Flash-Next`; binaries remain in `runtime/`.
These large files are excluded from Git. Scripts resolve project paths from
script locations and can run from another working directory.
Use `-ModelDirectory` to override the weights directory.
`Start-Gufo.ps1 -DryRun` checks sizes and prints the command without launching Gufo.

The last verified baseline used one session, a configured 32K context, a 2 GiB host
cache and MTP disabled. Loading and a short API response have been verified;
a fully populated 32K context has not been tested.

MTP with 32K failed session memory admission. The MTP head is downloaded.
The current experiment is a local build with corrected Windows memory
accounting, keeping the current GPU reservation. See
[BUILD-WDDM.md](../docs/BUILD-WDDM.md). Increasing the reservation has not been
shown necessary. Scripts do not change GPU settings or restart Windows.
The existing 96 GiB page file was left unchanged.

API: `http://127.0.0.1:18080/v1`, model `Qwen3.8-Flash-Next`.
Thinking is enabled by default. Port 8080 is occupied by AgentService.

New API checks and automated setup write to `logs/windows/`.
The original server writes to `logs/gufo-32k-ar.log`; historical logs are preserved.
`Complete-Setup.ps1` optionally automates SHA256 verification, background launch
and an API test. Run it only when no server is listening. It installs no service.

Detailed results are in the [handoff](../docs/HANDOFF.md).

Vision projector installation and image upload are prepared. Activate and test
them with `windows/Enable-Vision.ps1`; see [VISION.md](../docs/VISION.md).
