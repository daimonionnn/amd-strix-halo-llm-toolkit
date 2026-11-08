# AMD Strix Halo LLM Toolkit

Profile-based local LLM tools for AMD Ryzen AI Max+ 395 / Radeon 8060S with 128 GiB RAM.
Model definitions, engine installations and run profiles are configured separately.
The current default is **Gufo + Qwen3.8-Flash-Next UD-Q4_K_XL**.
The Windows setup works; the Ubuntu tools are ready for further implementation and GPU testing.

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

Windows now runs **128K + MTP + vision** using a local Gufo v0.31.0 build with
corrected WDDM memory accounting. Text generation, MTP draft acceptance and
real-image inference passed with the existing GPU reservation. Three uncached
130523-token prompts also passed. See [benchmark results](docs/BENCHMARKS.md#flash-next-windows-baseline)
and [local patched build](docs/BUILD-WDDM.md).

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
The Windows launcher now defaults to 128K (131072 tokens), one session and MTP enabled
with an adaptive draft cap of seven and vision enabled. This configuration is
running and passed text/image checks and three near-limit synthetic prompts.
The original runtime is preserved as a 32K AR fallback.

The ngram shard now resides on C: (Samsung 980 PRO), linked from its original
D: filename. Other weights remain on D:. Repeating the same benchmark showed
no overall throughput improvement; see [SSD comparison](docs/BENCHMARKS.md#flash-next-windows-ssd-before-after).
The [instrumented A/B/A follow-up](docs/BENCHMARKS.md#flash-next-windows-ssd-aba) found near-equal
throughput and no sustained C: disk contention in this cached workload.
See also the [comparison with public Strix Halo benchmarks](docs/BENCHMARKS.md#public-comparison),
including operating systems, model revisions and measurement limitations.

```powershell
.\windows\Test-Model.ps1
.\windows\Stop-Model.ps1
.\windows\Start-Model.ps1 -Profile flash-next-gufo
```

List available profiles with `python common/toolkit.py profiles`.
The default is selected in `config/defaults.json`. Existing `Start-Gufo.ps1`
and `Stop-Gufo.ps1` commands remain available. See
[profiles and engine adapters](docs/ARCHITECTURE.md) for adding models and engines.

The [Windows guide](windows/README.md) also covers installation on another system.
Moving the scripts preserved the existing binary and weights so the server could
keep running. Weights are stored in `D:\Models\Qwen3.8-Flash-Next`.

## Ubuntu: continuing development

Open this directory on Ubuntu and start with:

1. [Handoff and open tasks](docs/HANDOFF.md).
2. [Linux guide](linux/README.md).
3. [Testing and performance comparisons](docs/TESTING.md).

```bash
bash linux/diagnose.sh
python3 -m unittest discover -s tests -v
bash linux/start-model.sh --profile flash-next-gufo --dry-run
```

The default Linux model directory is `~/models/Qwen3.8-Flash-Next`.
Transfer the existing GGUF files and verify them against the same manifest.
The Linux binary is built separately under `runtime/linux/`.
Native Linux GPU inference, MTP and long contexts still need validation.

## Reproducibility

- Gufo v0.31.0 and its exact commit are pinned in `config/engines/gufo.json`.
- The model has a pinned Hugging Face revision and six SHA256 hashes.
- Windows defaults to 128K; the Linux profile retains the 32K baseline. Both use port 18080.
- Weights total approximately 115 GB including the MTP head and vision projector. Weights, binaries
  and raw logs are excluded from Git; transfer or download them separately on Linux.
- Scripts do not change BIOS, GPU reservations or GRUB/TTM settings, or reboot the host.
- The project does not install a system service or automatic startup task.
- Project documentation, scripts, comments, interface text and messages use English.

Upstream: [Gufo](https://github.com/gufo-org/gufo),
[Unsloth model](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF).
