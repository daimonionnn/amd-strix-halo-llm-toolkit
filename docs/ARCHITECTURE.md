# Models, engines and run profiles

The toolkit is organised around one machine and several things that change
independently: which model, which engine release, and which settings. Each has
its own registry under `config/`:

| Location | Responsibility |
|---|---|
| `config/models/<model-key>.json` | Served model ID, readable name, repository/revision, quantization, target weights, optional MTP/projector, manifest |
| `config/engines/<engine-key>.json` | Engine identity, adapter, pinned releases (commit, Windows ZIP hash) and named runtimes per platform |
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

The global and Linux default profile is `flash-next-huihui-gufo`. On Windows it was validated with Gufo v0.37.0 at 256K + MTP + vision; see [BENCHMARKS.md](BENCHMARKS.md#huihui-windows-v037). The original `flash-next-gufo` profile remains available explicitly. An optional `linux_profile` in `config/defaults.json` overrides the global selection on Linux. Explicit profile selection takes precedence. See [installation details](HUIHUI.md).
Resolution overlays common settings, then platform settings, then the selected
engine runtime. Command-line overrides apply last.

## Engine releases and runtimes

`config/engines/gufo.json` separates *what upstream published* from *what is
installed here*:

```json
"releases": {
  "v0.37.0": {"commit": "684b716a...", "windows_zip_sha256": "617c339c..."}
},
"platforms": {
  "windows": {
    "runtime": "v0.37.0",
    "runtimes": {
      "v0.37.0":      {"release": "v0.37.0", "binary": "runtime/gufo-v0.37.0/gufo.exe", "engine_version": "v0.37.0"},
      "v0.31.0-wddm": {"release": "v0.31.0", "binary": "runtime/gufo-v0.31.0-wddm/gufo.exe",
                       "build_manifest": "config/builds/gufo-wddm.json", "legacy_cli": true}
    }
  }
}
```

- `runtime` is the platform default; `--runtime` (Python, Bash) and `-Runtime`
  (PowerShell) select another one for a single launch. The resolved settings
  carry `engine_runtime`, `binary`, `engine_version` and the runtime's flags.
- A runtime with `build_manifest` is a local build; `Install-Gufo.ps1` installs
  only official releases, verified against `windows_zip_sha256`.
- `legacy_cli` marks builds older than v0.32.0. Only they receive
  `--prefill-chunk` and `--draft-tokens`: v0.32.0 deprecated the first (prompts
  beside decoders are split by layers) and v0.34.0 the second (each model sets
  its draft width, seven for Flash-Next). Newer releases ignore both with a
  warning; v0.31.0 still uses `--prefill-chunk`, whose default there is 512.
- Above the native 262,144 tokens the adapter adds `--enable-yarn`; Gufo
  rejects the flag at or below that.
- `linux/build-gufo.sh --release vX.Y.Z` builds any pinned release. The selected
  Linux runtime installs to its configured prefix, every other release to
  `runtime/linux/gufo-<release>/`, so a validated binary is never overwritten.

`windows/Project.ps1` mirrors `common/configuration.py`;
`tests/test_configuration.py` checks that both resolve every runtime identically.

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

`Start-Model.ps1` and `start-model.sh` are the only generic launchers. The
per-model launchers (`Start-FlashNext-*.ps1`, `start-flash-next-*.sh`) fix one
profile and forward every other option to them, so the script name says which
weights start. In `Start-Model.ps1` and `Stop-Model.ps1`, `-Original` and
`-Wddm` are shortcuts for `-Runtime v0.31.0` and `-Runtime v0.31.0-wddm`. The
Gufo-named Start/Stop/Test wrappers (`Start-Gufo.ps1`, `Stop-Gufo.ps1`,
`Test-Gufo.ps1`, `start-gufo.sh`) were removed on 2026-11-29. Gufo
build/install scripts stay explicitly engine-specific.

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
