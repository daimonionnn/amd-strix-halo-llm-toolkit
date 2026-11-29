# Windows 11

Tested on the MS-S1 MAX (Ryzen AI Max+ 395, Radeon 8060S, 128 GiB) with
Windows 11 build 26200, AMD driver 32.0.32015.7029 and PowerShell 7. Windows
PowerShell 5.1 also runs the scripts.

The default runtime is the **official Gufo v0.37.0 release**. On 2026-11-29 it
loaded the original Unsloth Flash-Next at **256K + MTP + vision**, passed the text
and image checks, completed a 258,108-token prompt (1602 tok/s prefill, 38.7 tok/s
decode) and ran the 128K benchmark suite at the same speed as the patched v0.31.0
build. See [results](../docs/BENCHMARKS.md#flash-next-windows-v037).

## What is installed on this machine

| Item | Location | State |
|---|---|---|
| Gufo v0.37.0 (default runtime) | `runtime/gufo-v0.37.0/` | Installed, validated at 128K and 256K |
| Gufo 0.31.0-wddm.1 (patched) | `runtime/gufo-v0.31.0-wddm/` | Installed; the only Windows runtime validated at 512K |
| Gufo v0.31.0 (original) | `runtime/gufo-v0.31.0/` | Installed; 32K AR fallback |
| Unsloth Qwen3.8-Flash-Next | `C:\Models\Qwen3.8-Flash-Next` | Installed, hashes verified |
| Huihui Flash-Next abliterated v2 | `C:\Models\Huihui-Qwen3.8-Flash-Next-abliterated-v2` | Installed, hashes verified; validated at 256K + MTP + vision on v0.37.0 |

`config/defaults.json` selects `flash-next-huihui-gufo`. On 2026-11-29 it passed
the text, image, tool-call and AR/MTP parity checks at 256K on v0.37.0 and ran the
benchmark suite at the original model's speed
([results](../docs/BENCHMARKS.md#huihui-windows-v037)). A fresh installation
downloads and checks the weights with:

```powershell
.\windows\Download-Model.ps1                       # default profile: Huihui, ~115 GB
.\windows\Verify-Model.ps1 -Sha256
```

## Start, test, stop

Run from the project root. The server runs in the foreground; stop it with
Ctrl+C or `Stop-Model.ps1` from another terminal.

```powershell
.\windows\Start-FlashNext-Unsloth.ps1               # original Unsloth weights
.\windows\Start-FlashNext-Huihui.ps1                # Huihui abliterated v2
.\windows\Test-Model.ps1                           # second terminal
.\windows\Stop-Model.ps1                           # stops whichever model holds the port
```

The two named launchers fix the profile and pass every other option to
`Start-Model.ps1`, the generic launcher, which takes `-Profile`. Options:

| Option | Effect |
|---|---|
| `-Profile <key>` | Run profile from `config/profiles/` (`Start-Model.ps1` only) |
| `-Runtime <name>` | Named runtime from `config/engines/gufo.json`: `v0.37.0`, `v0.31.0-wddm`, `v0.31.0` |
| `-Wddm`, `-Original` | Shortcuts for `-Runtime v0.31.0-wddm` and `-Runtime v0.31.0` |
| `-Context <tokens>` | Override the profile context for this launch; above 262,144 adds `--enable-yarn` |
| `-Mtp`, `-Mtp:$false`, `-NoVision` | Speculative decoding and image input |
| `-Port`, `-ModelDirectory`, `-Binary` | Other per-launch overrides |
| `-DryRun` | Check file sizes and print the engine command without starting it |

`Stop-Model.ps1` stops whichever configured Gufo runtime holds the port and
refuses to touch any other process. `Test-Model.ps1` uses the default profile's
model ID; pass `-Profile flash-next-gufo` when the original model is running.

The engine log goes to `logs/windows/<profile>/gufo.log` as UTF-8. Port 8080 is
taken by AgentService on this machine, so the API uses 18080.

## 512K context with YaRN

Flash-Next's native context is 262,144 tokens. Above that Gufo stretches positions
with YaRN, which needs `--enable-yarn`; the launcher adds it automatically. Only
the patched build has run 512K on Windows:

```powershell
.\windows\Stop-Model.ps1
.\windows\Start-FlashNext-Unsloth.ps1 -Wddm -Context 524288
```

On 2026-11-08 this loaded a 524,288-token session with MTP and vision and
completed a 307,031-token request at **1496 tok/s prefill and 40.6 tok/s
decode**, recovering all three audit codes, the last one past 256K. Minimum
available RAM was 12.8 GiB. Full 512K occupancy is untested. Details:
[docs/BENCHMARKS.md](../docs/BENCHMARKS.md#flash-next-512k-windows).

v0.37.0 is not expected to admit 512K: it caps state by free host RAM minus a
fixed 5.5 GiB margin, and a 512K session needs about 20 GB of state. Check the
live state after starting:

```powershell
$props = Invoke-RestMethod 'http://127.0.0.1:18080/props'
$props.build_info                               # runtime actually serving
$props.default_generation_settings.n_ctx        # loaded context
$props.modalities.vision
```

Return to the default runtime with `Stop-Model.ps1` and a launch without `-Wddm`.

## Memory on Windows

Weights live in shared system RAM. HIP reports zero free device memory once
they are loaded, so admission depends on the DXGI budget instead:

- **v0.37.0** (upstream since v0.33.0): free = min(DXGI budget − usage,
  available host RAM − 5.5 GiB). At 256K it needs ~10.2 GB of state, so roughly
  16 GB of available RAM after the weights load. When an application holds more,
  Gufo exits with `no session fits at this context, reduce --context`.
- **0.31.0-wddm.1** (our patch): free = DXGI budget − usage, with no host-RAM
  margin. That is why it still loads 512K, and also why a full 512K session can
  leave Windows with little memory.

Each load logs `event=state_capacity` (v0.37.0) or `[memory] source=wddm`
(patched build) with the figures used. Background: [docs/MEMORY.md](../docs/MEMORY.md).

## New installation

```powershell
.\windows\Install-Gufo.ps1                 # pinned v0.37.0 ZIP (SHA256-checked) and uv 0.13.7
.\windows\Download-Model.ps1
.\windows\Verify-Model.ps1 -Sha256
.\windows\Start-FlashNext-Huihui.ps1      # the default profile's model
```

`Install-Gufo.ps1 -Runtime v0.31.0` installs the original release instead. The
patched build is compiled by `Build-Gufo-Wddm.ps1`; see
[docs/BUILD-WDDM.md](../docs/BUILD-WDDM.md). Weights, binaries and logs stay out
of Git. Scripts resolve paths from their own location, so they work from any
working directory.

## Dashboard, vision and setup helpers

```powershell
.\windows\Start-Dashboard.ps1     # http://127.0.0.1:18081/
.\windows\Stop-Dashboard.ps1      # Gufo keeps running
```

See [docs/DASHBOARD.md](../docs/DASHBOARD.md). `Enable-Vision.ps1` restarts the
server with the projector and runs the image check ([docs/VISION.md](../docs/VISION.md)).
`Complete-Setup.ps1` optionally runs SHA256 verification, a background launch and
the API test; run it only while no server is listening. Neither installs a service.

## History

The first Windows runs (2026-11-07, 64 GiB BIOS GPU reservation) only loaded
32K without MTP: HIP's free-memory figure was zero after the weights, so 32K MTP
and 128K MTP + vision failed admission. The local WDDM patch fixed that for
v0.31.0; upstream fixed it in v0.33.0. Logs from those runs are kept under
`logs/` and summarised in [docs/HANDOFF.md](../docs/HANDOFF.md).
