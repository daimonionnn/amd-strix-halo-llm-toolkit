# AMD Strix Halo LLM Toolkit

Launch profiles, scripts and measurements for running large language models on a
**single AMD Ryzen AI Max+ 395 (Radeon 8060S, `gfx1151`) with 128 GiB of unified
memory**, on Windows 11 and native Ubuntu 26.10, with the
[Gufo](https://github.com/gufo-org/gufo) engine.

> **Unified memory is the whole budget.** The GPU has no memory of its own: weights,
> KV state, the OS and every open application share the same 128 GiB of LPDDR5X.
> Qwen3.8-Flash-Next at UD-Q4_K_XL with the MTP head and vision projector is
> ~115 GB on disk and occupies ~89 GB of GPU budget once loaded; a 256K session
> adds ~10 GB of state (Gufo's own figure at load). On Windows, Gufo v0.37.0 also
> keeps 5.5 GiB of host RAM free beyond that, so **256K starts only when about
> 16 GB of RAM is still available after the weights load** — close large
> applications first. The first of two 256K loads on 2026-11-29 was refused this
> way. See [Hardware](#hardware) and [docs/MEMORY.md](docs/MEMORY.md).

The default profile is **`flash-next-huihui-gufo`**: Huihui's abliterated
Qwen3.8-Flash-Next v2 (UD-Q4_K_XL-V2) at 256K context with MTP speculative
decoding and image input. It is validated on Ubuntu; on Windows its weights are
not installed yet, so the validated Windows profile today is
**`flash-next-gufo`** (the original Unsloth weights).

Every profile serves an OpenAI-compatible API on `http://127.0.0.1:18080/v1`
(listening on all interfaces, so also reachable from the LAN). One profile runs
at a time. The web dashboard is on `http://127.0.0.1:18081/`.

## Models

| Model | Profile | Windows | Ubuntu | Details |
|---|---|---|---|---|
| **Qwen3.8-Flash-Next** (Unsloth UD-Q4_K_XL) — MoE, text + images, 262K native context | `flash-next-gufo` | Validated: 256K + MTP + vision (v0.37.0), 512K YaRN (v0.31.0-wddm) | Validated: 128K MTP suite, 307K request at 512K YaRN | [manifest](models/qwen3.8-flash-next/manifest.json) |
| **Huihui Qwen3.8-Flash-Next abliterated v2** (UD-Q4_K_XL-V2) — same architecture, refusals removed | `flash-next-huihui-gufo` (default) | Configured, **not validated** (weights not installed) | Validated: 256K + MTP + vision, tool calls, AR/MTP parity | [docs/HUIHUI.md](docs/HUIHUI.md) |

Both use the original Unsloth shared-Q8_0 MTP head. Model identity, revisions and
SHA256 hashes are pinned in `config/models/` and `models/*/manifest.json`.

## Engine runtimes

Gufo is the only engine. Each platform lists named runtimes in
[config/engines/gufo.json](config/engines/gufo.json); one is the default and the
others stay selectable with `-Runtime` (Windows) or `--runtime` (Linux).

| Platform | Runtime | Status | Use it for |
|---|---|---|---|
| Windows | **`v0.37.0`** (default) | Official release, SHA256-pinned. 256K + MTP + vision validated 2026-11-29, including a 258K-token prompt | Everyday use, up to 256K |
| Windows | `v0.31.0-wddm` | Local build with our WDDM memory patch ([docs/BUILD-WDDM.md](docs/BUILD-WDDM.md)) | **512K with YaRN**. By v0.37.0's own admission arithmetic (~20 GB of state plus the 5.5 GiB margin) it would not fit; not attempted |
| Windows | `v0.31.0` | Original official release | 32K AR fallback, historical baseline |
| Linux | **`v0.31.0`** (default) | Native ROCm 10.0 build, validated | Everything on Ubuntu until v0.37.0 is built there |

Gufo v0.33.0 added its own DXGI-budget admission for Windows iGPUs, which is what
our WDDM patch did for v0.31.0, so the official v0.37.0 build now runs 256K on
Windows without a local patch. The Linux build of v0.37.0 is pinned and
scripted (`bash linux/build-gufo.sh --native --release v0.37.0`) but has not been
run on Ubuntu yet; see [TODO.md](TODO.md).

## Results

Full tables, methods and evidence paths: **[docs/BENCHMARKS.md](docs/BENCHMARKS.md)**.
All numbers are Qwen3.8-Flash-Next UD-Q4_K_XL, one session, MTP on, vision
resident, thinking off, temperature 0, medians of three trials unless noted.

| Setup | Prose TG | Code TG | Slovak TG | Prefill 32K | Prefill 128K | Longest prompt |
|---|---:|---:|---:|---:|---:|---|
| Windows, Gufo v0.37.0, 2026-11-29 | 35.3 | 66.5 | 29.2 | 1709 | 1666 | 258,108 tokens at 256K: 1602 tok/s prefill, 38.7 tok/s decode |
| Windows, Gufo v0.31.0-wddm, same day | 36.1 | 62.6 | 30.4 | 1732 | 1640 | 307,031 tokens at 512K YaRN (2026-11-08): 1496 / 40.6 tok/s |
| Ubuntu 26.10, Gufo v0.31.0, 2026-11-08 | 40.6 | 71.7 | 32.7 | 1820 | 1734 | 307,031 tokens at 512K YaRN: 1627 / 47.9 tok/s |

In short:

- **Upgrading Windows to v0.37.0 is about speed-neutral.** Code generation is
  6 % faster, prose and Slovak 2–4 % slower, prefill within ±3 %, and
  time-to-first-token on short prompts is ~0.1 s longer. The gain is an official
  build with six releases of fixes (MTP backoff recovery, Windows listener
  exclusivity, RAM-cache release under memory pressure, a new HTTP server) and no
  local patch to maintain.
- **Ubuntu is the faster platform** on this machine: 9–16 % higher decode and
  6–8 % higher prefill than Windows on identical requests. The builds, runtime
  libraries and memory layout differ, so this is a platform comparison, not an
  isolated OS effect.
- **Huihui runs at the same speed as the original** on Ubuntu (single-pass
  check: 40.5 / 70.8 / 33.1 tok/s); its quality and refusal behaviour have not
  been evaluated.
- **Slovak decodes slowest everywhere** (lower MTP acceptance, ~45 %), code
  fastest (~79 %).

## Quick start

### Windows 11 (PowerShell 7, from the project root)

```powershell
.\windows\Install-Gufo.ps1                         # pinned Gufo v0.37.0 + uv
.\windows\Download-Model.ps1 -Profile flash-next-gufo
.\windows\Verify-Model.ps1 -Profile flash-next-gufo -Sha256
.\windows\Start-FlashNext-Unsloth.ps1             # 256K + MTP + vision, foreground
.\windows\Test-Model.ps1 -Profile flash-next-gufo  # in a second terminal
```

512K with YaRN uses the patched build; `--enable-yarn` is added automatically
above 262,144 tokens:

```powershell
.\windows\Start-FlashNext-Unsloth.ps1 -Wddm -Context 524288
```

More in the [Windows guide](windows/README.md).

### Ubuntu 26.10 (Bash, from the project root)

```bash
bash linux/diagnose.sh
bash linux/install-dependencies-ubuntu.sh
bash linux/build-gufo.sh --native
bash linux/verify-model.sh --sha256
bash linux/start-flash-next-huihui.sh              # or start-flash-next-unsloth.sh; foreground
bash linux/test-api.sh                             # in a second terminal
```

More in the [Linux guide](linux/README.md) and [docs/UBUNTU.md](docs/UBUNTU.md).

> **Note:** Qwen3.8 thinks by default. With a small `max_tokens` the whole budget
> can go to `reasoning_content` and leave `content` empty; send
> `"chat_template_kwargs": {"enable_thinking": false}` for plain answers.

## Scripts

Each model has its own launcher, so the script name says what starts:

| Windows | Linux | Starts |
|---|---|---|
| `Start-FlashNext-Unsloth.ps1` | `start-flash-next-unsloth.sh` | Original Unsloth Qwen3.8 Flash-Next UD-Q4_K_XL (`flash-next-gufo`) |
| `Start-FlashNext-Huihui.ps1` | `start-flash-next-huihui.sh` | Huihui abliterated Flash-Next v2 UD-Q4_K_XL-V2 (`flash-next-huihui-gufo`) |

They take the same options as `Start-Model` / `start-model.sh` except the profile. Every launch
also prints the model name and its Hugging Face repository first.

| Windows | Linux | Does |
|---|---|---|
| `Start-Model.ps1` | `start-model.sh` | Generic launcher: verify file sizes, then start any profile in the foreground. `-Profile`, `-Runtime` (or `-Wddm`, `-Original`), `-Context`, `-Port`, `-Mtp`, `-NoVision`, `-DryRun` |
| `Stop-Model.ps1` | Ctrl+C | Stop the server on the profile's port, only if it is one of the configured Gufo runtimes |
| `Test-Model.ps1` | `test-api.sh` | Short API smoke test: identity, readiness and a non-empty answer |
| `Install-Gufo.ps1` | `build-gufo.sh` | Install the pinned official release (Windows) or build a pinned commit (Linux) |
| `Download-Model.ps1`, `Verify-Model.ps1` | `download-model.sh`, `verify-model.sh` | Fetch pinned weights; check sizes, or SHA256 with `-Sha256` / `--sha256` |
| `Start-Dashboard.ps1`, `Stop-Dashboard.ps1` | `start-dashboard.sh` | Web dashboard on port 18081 |
| `Build-Gufo-Wddm.ps1` | — | Rebuild the patched v0.31.0 runtime |
| — | `diagnose.sh`, `install-dependencies-ubuntu.sh` | Read-only host diagnostics; Ubuntu 26.10 ROCm packages |

Shared tools, Python 3.10+ standard library only:

```bash
python common/toolkit.py profiles                  # profiles, runtimes, contexts
python common/toolkit.py serve --profile flash-next-gufo --runtime v0.31.0-wddm --dry-run
python common/benchmark.py --profile flash-next-gufo
python -m unittest discover -s tests -v
```

### Dashboard

```powershell
.\windows\Start-Dashboard.ps1
```

Chat, prefill and decode charts, context use, API activity and CPU/RAM/GPU
telemetry. It reads Gufo's global `/metrics` and `/slots`, so clients that talk to
Gufo directly (Hermes, scripts, IDEs) show up too. See [docs/DASHBOARD.md](docs/DASHBOARD.md).

## Layout

```
.
├── README.md
├── TODO.md                   planned engines and models (nothing registered until tested)
├── config/
│   ├── defaults.json         default profile (`linux_profile` overrides it on Linux)
│   ├── models/               model identity, revision, artifacts
│   ├── engines/gufo.json     pinned releases and named runtimes per platform
│   ├── profiles/             model + engine + settings, with Windows/Linux overrides
│   └── builds/               provenance of local builds
├── models/<model>/manifest.json   file sizes and SHA256 (weights are not tracked)
├── common/                   profile resolver, toolkit CLI, benchmark, dashboard server
│   └── engines/gufo.py       profile → Gufo command line
├── gui/                      dashboard, plain HTML/CSS/JS, no build step or CDN
├── windows/                  PowerShell launchers, WDDM build, Windows telemetry
├── linux/                    Bash launchers, native/Nix build, Linux telemetry
├── tests/                    CPU tests; live vision and browser checks
├── docs/                     benchmarks, architecture, platform and model notes
├── runtime/  downloads/  upstream/  logs/     local binaries, archives, sources, evidence (not tracked)
```

## Adding a model, profile or runtime

1. **Model:** add `config/models/<key>.json` (repository, pinned revision, target,
   optional `mtp` and `vision`) and `models/<key>/manifest.json` with sizes and
   SHA256. A different quantization is a different key.
2. **Profile:** add `config/profiles/<model>-<engine>.json` with common settings
   and a `platforms.windows` / `platforms.linux` block for model directory,
   context and MTP. Leave out a platform until it is tested there.
3. **Gufo release:** add it under `releases` in `config/engines/gufo.json` (tag
   commit and, for Windows, the release ZIP's SHA256), then a named runtime under
   the platform. Mark builds older than v0.32.0 `legacy_cli` so they still get
   `--prefill-chunk` and `--draft-tokens`. Switch the platform's `runtime` only
   after text, image and long-context checks pass.
4. **Engine:** add an adapter in `common/engines/` and register it; dashboard and
   benchmark timing extraction are Gufo-specific today.
5. Record results in [docs/BENCHMARKS.md](docs/BENCHMARKS.md) with date, versions
   and the evidence path under `logs/`.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Hardware

- **Minisforum MS-S1 MAX**: AMD Ryzen AI Max+ 395, Radeon 8060S (`gfx1151`,
  40 CUs), 128 GiB LPDDR5X unified memory.
- **BIOS UMA reservation: 1 GiB** since 2026-11-08 (it was 64 GiB for the first
  Windows runs). Windows now sees 126.6 GiB and gives Gufo a ~108 GB DXGI budget;
  Ubuntu sees ~124.5 GiB with a 120 GiB GTT cap (`ttm.pages_limit`, see
  [linux/grub/](linux/grub/)).
- Windows 11 build 26200, AMD driver 32.0.32015.7029, TheRock ROCm 10.0 bundled
  with Gufo; Ubuntu 26.10, kernel 7.3, Ubuntu's ROCm 10.0 packages.
- Scripts never change BIOS, driver, GRUB or TTM settings, never reboot and install
  no services. Those changes were made by hand and are documented in
  [docs/UBUNTU.md](docs/UBUNTU.md) and [docs/MEMORY.md](docs/MEMORY.md).

## Documentation

| Document | Contents |
|---|---|
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Every measurement, method, public comparisons |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Registry layout, profile resolution, runtimes, adapters |
| [docs/HANDOFF.md](docs/HANDOFF.md) | Current state and history, Windows → Ubuntu |
| [docs/HUIHUI.md](docs/HUIHUI.md) | Huihui model provenance and validation |
| [docs/BUILD-WDDM.md](docs/BUILD-WDDM.md) | The patched v0.31.0 Windows build |
| [docs/MEMORY.md](docs/MEMORY.md) | Unified memory, WDDM and HIP accounting |
| [docs/UBUNTU.md](docs/UBUNTU.md), [docs/TESTING.md](docs/TESTING.md) | Native Ubuntu setup; test plan |
| [docs/DASHBOARD.md](docs/DASHBOARD.md), [docs/VISION.md](docs/VISION.md) | Dashboard metrics; image input |

Upstream: [Gufo](https://github.com/gufo-org/gufo) (MIT),
[Unsloth Qwen3.8-Flash-Next GGUF](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF),
[Huihui abliterated v2 GGUF](https://huggingface.co/huihui-ai/Huihui-Qwen3.8-Flash-Next-abliterated-v2-GGUF).
Weights keep their own licenses.
