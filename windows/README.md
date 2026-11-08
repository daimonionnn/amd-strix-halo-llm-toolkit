# Windows 11

Tested on MS-S1 MAX, Ryzen AI Max+ 395, Radeon 8060S and 128 GiB RAM.
Gufo v0.31.0 with bundled ROCm 10.0.0; PowerShell 7.

The selected runtime is now the local `0.31.0-wddm.1` build. It successfully
loaded 128K + MTP + vision and passed text/image checks with unchanged
GPU settings. Three uncached 130523-token prompts subsequently passed;
see [benchmark results](../docs/BENCHMARKS.md#flash-next-windows). The original build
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
to change the Windows default; it is currently `262144` (256K).
The selected profile also has `mtp: true`, `draft_tokens: 7` and `vision: true`.
These are requested launcher settings; successful runtime activation must be verified.
Both `Start-Gufo.ps1` and `Enable-Vision.ps1` read this value. Override it for
one launch with `Start-Gufo.ps1 -Context 131072`. Changes require a Gufo restart.
Engine binaries and provenance are in `config/engines/gufo.json`; model identity
is in `config/models/qwen3.8-flash-next-ud-q4-k-xl.json`.
Generic entry points are `Start-Model.ps1`, `Stop-Model.ps1` and `Test-Model.ps1`,
all accepting `-Profile`. See [architecture](../docs/ARCHITECTURE.md).
Weights are in `C:\Models\Qwen3.8-Flash-Next`; binaries remain in `runtime/`.
These large files are excluded from Git. Scripts resolve project paths from
script locations and can run from another working directory.
Use `-ModelDirectory` to override the weights directory.
`Start-Gufo.ps1 -DryRun` checks sizes and prints the command without launching Gufo.

## 512K context with YaRN

The local WDDM build supports `--context 524288 --enable-yarn`. Flash-Next's
native context is 262144 tokens; above that boundary Gufo applies YaRN, with
factor two for a 512K session. A 512K session with MTP and vision loaded and
completed a 307031-token request at **1496.19 prefill tokens/s** and
**40.59 decode tokens/s**, recovering all three audit codes. Minimum sampled
available system RAM was 12.80 GiB. These are one-trial measurements;
full 512K occupancy remains untested. See [results and evidence](../docs/BENCHMARKS.md#flash-next-512k-windows).

The PowerShell launchers do not currently forward a YaRN switch. Use the
following direct engine command in **PowerShell 7 from the project root**.
It runs in the foreground and preserves MTP, vision, one session, prefill
chunk 4096 and a 2 GiB host cache. Stop the current server before launching:

```powershell
.\windows\Verify-Model.ps1 -Profile flash-next-gufo
.\windows\Stop-Model.ps1 -Profile flash-next-gufo
$modelDirectory = 'C:\Models\Qwen3.8-Flash-Next'
$binary = (Resolve-Path '.\runtime\gufo-v0.31.0-wddm\gufo.exe').Path
$logDirectory = Join-Path $PWD 'logs/windows/flash-next-gufo'
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
& $binary serve llm `
    --model "$modelDirectory\UD-Q4_K_XL\Qwen3.8-Flash-Next-UD-Q4_K_XL-00001-of-00004.gguf" `
    --host 127.0.0.1 --port 18080 --served-model-name Qwen3.8-Flash-Next `
    --sessions 1 --context 524288 --enable-yarn `
    --prefill-chunk 4096 --cache-ram-bytes 2147483648 `
    --speculative mtp `
    --mtp-model "$modelDirectory\MTP\mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf" `
    --draft-tokens 7 --mmproj "$modelDirectory\mmproj-BF16.gguf" `
    2>&1 | Tee-Object -FilePath (Join-Path $logDirectory 'gufo.log') -Append
```

Wait for `event=load_completed` and `event=listening`. In a second PowerShell
terminal, from the project root, verify the live capacity and API response:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/ready'
$props = Invoke-RestMethod 'http://127.0.0.1:18080/props'
$props.default_generation_settings.n_ctx # Expected: 524288
$props.modalities.vision # Expected: True
Invoke-RestMethod 'http://127.0.0.1:18080/slots' | ConvertTo-Json -Depth 5
.\windows\Test-Model.ps1 -Profile flash-next-gufo
```

The slot should report `n_ctx: 524288` and `speculative: true`. A short API
test checks the server but does not exercise YaRN above 256K. The measured
307K request did cross that boundary. Allow output tokens within the total
context limit. Simply changing the profile context to 524288 is insufficient
because above-native contexts also require `--enable-yarn`.

To return to the configured 256K default, stop the foreground process with
Ctrl+C (or use the stop command below in another terminal), then run:

```powershell
.\windows\Stop-Model.ps1 -Profile flash-next-gufo
.\windows\Start-Model.ps1 -Profile flash-next-gufo
```

The 512K command does not modify the profile default. Omit `--enable-yarn`
when using the native 256K context; Gufo rejects this flag at native or smaller
contexts. Linux GPU operation at either capacity remains unvalidated.

## Historical Windows baseline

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
