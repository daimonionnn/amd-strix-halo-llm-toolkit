# AMD Strix Halo LLM Toolkit

Profile-based local LLM tools for AMD Ryzen AI Max+ 395 / Radeon 8060S with 128 GiB RAM.
Model definitions, engine installations and run profiles are configured separately.
The Windows default is **Gufo + Qwen3.8-Flash-Next UD-Q4_K_XL**.
Linux now defaults to **Gufo + Huihui Flash-Next abliterated v2, UD-Q4_K_XL-V2**,
at 256K with MTP and vision. [Huihui installation and validation](docs/HUIHUI.md).
Planned integrations and models: [TODO](TODO.md).
Windows and native Ubuntu 26.10 both run the model. Ubuntu passed the matched
128K MTP benchmark and the exact Windows 307K audit at 512K YaRN capacity.
See [performance comparison](docs/BENCHMARKS.md#flash-next-ubuntu); those
benchmarks use the original Unsloth model, not the later Huihui installation.

## Web dashboard

Chat, prefill/TG charts, context, API activity history, and CPU/RAM/GPU telemetry:
**http://127.0.0.1:18081/**. Includes Hermes and other clients connected directly to Gufo.

```powershell
.\windows\Start-Dashboard.ps1
```

```bash
bash linux/start-dashboard.sh
```

[Dashboard guide and metric definitions](docs/DASHBOARD.md).

Windows defaults to **256K + MTP + vision** using a local Gufo v0.31.0 build
with corrected WDDM memory accounting. A **512K session with YaRN** also loaded
and completed a 307031-token request at **1496.19 prefill tokens/s** and
**40.59 decode tokens/s**, with all three audit-code checks passing. Full 512K
occupancy remains untested. See [results](docs/BENCHMARKS.md#flash-next-512k-windows),
[512K activation](windows/README.md#512k-context-with-yarn) and
[local patched build](docs/BUILD-WDDM.md).

## Project layout

```text
windows/   PowerShell: installation, downloads, verification, start/stop, API tests
linux/     Bash: diagnostics, Nix build, downloads, verification, startup, API tests
common/    Shared Python tools using only the standard library
gui/       Local HTML/CSS/JS interface, with no build step or CDN
config/    Models, engines, named run profiles and the selected default
models/    File paths, sizes and SHA256 manifest; weights are excluded from Git
tests/     CPU tests for integrity, command arguments and API validation
docs/      Results, open questions and Ubuntu handoff
runtime/   Local binaries and caches, ignored by Git
downloads/ Installation archives, ignored by Git
logs/      Local results and logs, ignored by Git
upstream/  Engine source checkouts, ignored by Git
```

## Windows: working configuration

API: `http://127.0.0.1:18080/v1`, model ID `Qwen3.8-Flash-Next`.
The Windows launcher defaults to 256K (262144 tokens), one session and MTP enabled
with an adaptive draft cap of seven and vision enabled. The configured default
is separate from the live server: 512K uses a per-launch YaRN override.
Earlier 128K text/image checks and three near-limit synthetic prompts passed.
The original runtime is preserved as a 32K AR fallback.

Model artifacts are configured under `C:\Models\Qwen3.8-Flash-Next`.
See [latest benchmark results](docs/BENCHMARKS.md#flash-next-512k-windows).
See also the [comparison with public Strix Halo benchmarks](docs/BENCHMARKS.md#public-comparison),
including operating systems, model revisions and measurement limitations.

```powershell
.\windows\Test-Model.ps1
.\windows\Stop-Model.ps1
.\windows\Start-Model.ps1 -Profile flash-next-gufo
```

List available profiles with `python common/toolkit.py profiles`.
The default is selected in `config/defaults.json` (`linux_profile` overrides
`profile` on Linux). Existing `Start-Gufo.ps1`
and `Stop-Gufo.ps1` commands remain available. See
[profiles and engine adapters](docs/ARCHITECTURE.md) for adding models and engines.

The [Windows guide](windows/README.md) also covers installation on another system.
Moving the scripts preserved the existing binary and weights so the server could
keep running. Weights are stored in `C:\Models\Qwen3.8-Flash-Next`.

## Ubuntu: native setup and validation

Open this directory on Ubuntu and start with:

1. [Handoff and open tasks](docs/HANDOFF.md).
2. [Linux guide](linux/README.md).
3. [Testing and performance comparisons](docs/TESTING.md).

```bash
bash linux/diagnose.sh
python3 -m unittest discover -s tests -v
bash linux/start-model.sh --profile flash-next-gufo --dry-run
```

The default Linux model directory is now
`~/ai/models/Huihui-Qwen3.8-Flash-Next-abliterated-v2`. The original
`flash-next-gufo` profile retains `~/ai/models/Qwen3.8-Flash-Next`.
Transfer the existing GGUF files and verify them against the same manifest.
The Linux binary is built separately under `runtime/linux/` with
`bash linux/build-gufo.sh --native` after installing Ubuntu dependencies.
The local host now uses 1 GiB BIOS UMA and a live 120 GiB GTT cap. Native Linux
32K AR and 128K MTP text/image checks passed, along with three 130523-token
prompts and a 307031-token audit at 512K YaRN capacity. Full 512K input and
extended stability remain untested.

## Reproducibility

- Gufo v0.31.0 and its exact commit are pinned in `config/engines/gufo.json`.
- The model has a pinned Hugging Face revision and six SHA256 hashes.
- Windows and Linux default to 256K with MTP enabled. Both use port 18080.
- Weights total approximately 115 GB including the MTP head and vision projector. Weights, binaries
  and raw logs are excluded from Git; transfer or download them separately on Linux.
- Scripts do not change BIOS, GPU reservations or GRUB/TTM settings, or reboot the host.
- The project does not install a system service or automatic startup task.
- Project documentation, scripts, comments, interface text and messages use English.

Upstream: [Gufo](https://github.com/gufo-org/gufo),
[Unsloth model](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF).
