# Models, engines and run profiles

The project name, AMD Strix Halo LLM Toolkit, already covers multiple models
and engines. It remains the hardware-oriented workspace for Windows and Ubuntu.
The configuration now separates three things that change independently:

| Location | Responsibility |
|---|---|
| `config/models/<model-key>.json` | Served model ID, readable name, repository/revision, quantization, target weights, optional MTP/projector, manifest |
| `config/engines/<engine-key>.json` | Engine identity, adapter name, upstream revision, platform binaries and build provenance |
| `config/profiles/<profile-key>.json` | A model-engine combination, inference settings, and Windows/Linux overrides including weight directories |
| `config/defaults.json` | Selected profile when no profile is supplied |
| `config/builds/` | Local build hashes and provenance referenced by engine installations |
| `models/<model-key>/manifest.json` | Weight filenames, byte lengths and SHA256 hashes |
| `common/configuration.py` | Profile resolution, independent of the engine CLI |
| `common/engines/` | Engine-specific CLI adapters |
| `windows/`, `linux/` | Platform entry points, builds and hardware telemetry |

The existing manifest remains in `models/qwen3.8-flash-next/` to preserve its
references.

Model definitions may include an `artifact_sources` mapping keyed by manifest
path when an optional sidecar comes from another repository. Each override
specifies its actual `repository` and pinned `revision`; omitted entries use
the model's primary repository and revision. The shared downloader groups
files by source, while one manifest still verifies all installed artifacts.
This supports separately published predictors without copying their provenance
into the target model's repository identity.

Registry keys are stable, lowercase identifiers. The served model
ID is separate from that key and may retain the model vendor's capitalization.

The global default profile is `flash-next-gufo`, selecting model key
`qwen3.8-flash-next-ud-q4-k-xl` and engine `gufo`. Windows resolves to the
tested WDDM build, 256K, MTP and vision; Linux selects 256K with MTP enabled.
An optional `linux_profile` in `config/defaults.json` selects a Linux-specific
default while `profile` remains the global/Windows fallback. Explicit `--profile`
selection takes precedence. This allows a Linux-validated model to be selected
without registering untested Windows settings. The current Linux override is
`flash-next-huihui-gufo`, the separately validated Huihui v2 model at 256K with
MTP and vision; see [installation details](HUIHUI.md).
Resolution overlays common settings, then platform settings, then the engine's
platform installation. Command-line overrides apply last.

## Selecting a profile

```powershell
python common/toolkit.py profiles
python common/toolkit.py show --platform windows --profile flash-next-gufo
.\windows\Start-Model.ps1 -Profile flash-next-gufo -DryRun
.\windows\Start-Model.ps1 -Profile flash-next-gufo
.\windows\Test-Model.ps1 -Profile flash-next-gufo
.\windows\Start-Dashboard.ps1 -Profile flash-next-gufo
.\windows\Stop-Model.ps1 -Profile flash-next-gufo
```

```bash
python3 common/toolkit.py profiles --platform linux
bash linux/start-model.sh --profile flash-next-gufo --dry-run
bash linux/start-model.sh --profile flash-next-gufo
bash linux/test-api.sh --profile flash-next-gufo
bash linux/start-dashboard.sh --profile flash-next-gufo
```

The Windows model download and verification helpers also accept `-Profile`;
their Linux equivalents accept `--profile`. Run commands from the project root
or use absolute script paths. Scripts resolve configuration from their own location.

The Gufo-named scripts remain compatibility entry points. New engine-neutral
automation should use Start/Stop/Test-Model on Windows or start-model.sh on Linux.
Gufo build/install scripts stay explicitly engine-specific. Windows runtime
overrides `Start-Gufo.ps1 -Original` and `-Wddm` still work.

## Adding another model

For a model such as Qwen3.8 27B:

1. Select and verify the actual repository, revision, quantization and artifacts.
2. Add a model JSON file and weight manifest. `mtp` and `vision` are optional;
   omit them if the selected artifact has no corresponding file.
3. Add a profile referencing the model key and an existing compatible engine.
   Set the model directory independently for Windows and Linux. Set `mtp` and
   `vision` false unless the selected model/engine combination supports them.
4. Use a different API port if running multiple profiles at once. Also use a
   separate dashboard port for each instance. Profiles select one model per
   server; they do not implement automatic model loading or scheduling.
5. Dry-run, verify/download weights, then validate actual text/image behavior
   and memory use. Only then change `config/defaults.json` if desired.

A different quantization is a different model key and manifest; it can share
the served model ID. An alternate engine uses another profile referencing the
same model key, when its artifact format is compatible. No speculative Qwen27B
or Halogen entry is installed by this refactor.

## Adding another engine

Gufo is the implemented engine. Its adapter translates a resolved profile into
an argument list in `common/engines/gufo.py`; paths stay separate arguments,
including paths with spaces. A new engine such as Halogen needs its real CLI
and a validated runtime before registering another adapter in
`common/engines/__init__.py`. Merely adding an engine JSON does not enable it;
unsupported adapters fail explicitly.

Dashboard monitoring and benchmark timing extraction currently use Gufo's
`/props`, `/slots`, metrics, log schema and response timings. They reject
unsupported adapters. A new engine also needs a telemetry adapter and API
smoke/benchmark integration based on its actual capabilities. Hardware telemetry
and the browser assets can be reused. Missing metrics must remain unavailable.

The GUI displays the live model and selected engine/profile rather than fixed
Flash-Next branding. Chat routes to the live model ID returned by the server.
Changing profile selection requires starting the relevant server/dashboard;
there is no browser control that silently swaps a running model.

## Logs, benchmarks and migration

New launchers log to `logs/<platform>/<profile>/<engine>.log`. New smoke results
use that profile directory. New benchmark runs use
`logs/benchmarks/<profile>/<UTC timestamp>/`; metadata records both the selected
configuration and actual server properties. Benchmark prefill sizes adapt to
the loaded context and can be overridden with `--prefill-sizes 0 4096 16384`.

Existing binaries, GGUF files, raw logs and historical benchmark evidence retain
their locations. The default Flash-Next dashboard still reads its historical
Gufo logs in addition to new profile logs. Other profiles use their own logs.
The original flat config/model.json, config/windows.json and config/linux.json
were replaced by the registry. Earlier benchmark metadata preserves snapshots
of the settings used at the time.

## Listener and local API clients

A profile's `host` selects the engine bind address. With `0.0.0.0`, the engine
listens on all IPv4 interfaces; local dashboard, smoke and benchmark clients
use `127.0.0.1` as their destination. LAN clients use an actual host address,
not the wildcard bind address. The dashboard retains its own loopback listener.
