# Huihui Flash-Next installation and validation

Installed and tested on native Ubuntu on November 8, 2026. The model is an
additional profile; the original Unsloth weights and benchmark evidence remain
available under `flash-next-gufo`.

## Artifacts and provenance

- Repository: `huihui-ai/Huihui-Qwen3.8-Flash-Next-abliterated-v2-GGUF`.
- Pinned revision: `6e298f56319a5735f88ae952dd27222369f2f44a`.
- Target: the four shards under `unsloth-UD-Q4_K_XL-V2/`, the publisher's
  recalibrated UD-Q4_K_XL variant.
- Projector: `mmproj-Qwen3.8-Flash-Next-BF16.gguf` from that same revision.
- Local directory: `~/ai/models/Huihui-Qwen3.8-Flash-Next-abliterated-v2`.
- Model definition: `config/models/huihui-qwen3.8-flash-next-v2-ud-q4-k-xl.json`.
- Profile: `config/profiles/flash-next-huihui-gufo.json`.
- File sizes and SHA256 hashes: `models/huihui-qwen3.8-flash-next-v2-ud-q4-k-xl/manifest.json`.

The five publisher artifacts total 112242197792 bytes. All downloaded files
passed SHA256 verification against the pinned Hugging Face LFS metadata. The
four shard headers were inspected before runtime testing; none uses Q6_K,
which the current Gufo HIP target rejects. The publisher's patch script was
not used, and no existing weights were modified.

The repository does not supply a separate MTP predictor. A separate local copy
of the existing Unsloth shared-Q8_0 sidecar was installed and SHA256-verified:
`MTP/mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf`, from
`unsloth/Qwen3.8-Flash-Next-GGUF` revision
`d96201194f103c906994f283f504209dc8d2a10c`. It is the original predictor, not an
abliterated MTP model. Its distinct provenance is recorded in `artifact_sources`
so the shared downloader obtains it from its own pinned repository. Total
installed artifact size including this sidecar is 115028766048 bytes.

Publisher documentation:
[Huihui model card](https://huggingface.co/huihui-ai/Huihui-Qwen3.8-Flash-Next-abliterated-v2-GGUF/tree/6e298f56319a5735f88ae952dd27222369f2f44a).

## Native validation

The existing pinned Gufo v0.31.0 native binary was used without rebuilding or
patching it. The original server was stopped before loading the new model.
Both AR and MTP runs used 262144 context tokens, one session, vision enabled,
prefill chunk 4096 and a 2 GiB host cache.

- AR loading completed in 14.489 seconds; MTP loading in 14.646 seconds.
- Readiness, model identity and the shared `Hello` API smoke test passed.
- Short English explanation, Python function and Slovak text probes returned
  nonempty output. With temperature zero, seed 42, thinking off and prompt
  reuse disabled, all three MTP continuations exactly matched their AR runs.
- Those MTP probes proposed 147 draft tokens and accepted 92 (62.6%). This is
  a small compatibility check, not a representative acceptance benchmark.
- The image fixture was identified as a red square and a blue circle.
- A required `get_weather` function call returned valid arguments for Bratislava.
- The dashboard reports the new model, an active upstream and 262144 context.

At MTP load completion Gufo reported 93084 MiB device memory used out of
122880 MiB and 27699 MiB host memory available. These are separate runtime
accounting readings and must not be added as physical memory usage.

These checks establish basic operation with this binary and the selected
sidecar. A filled 256K context, broad quality evaluation, refusal behavior,
extended stability and the repeated comparison benchmark suite have not been
tested for Huihui. A later single-pass speed check is recorded below. Existing Windows/Ubuntu throughput tables describe the
original Unsloth model, not this derivative.

## Windows validation

On November 29, 2026 the Windows weights were downloaded to
`C:\Models\Huihui-Qwen3.8-Flash-Next-abliterated-v2` and all six hashes verified.
On the official Gufo v0.37.0 release at 256K + MTP + vision, readiness, smoke,
image and tool-call checks passed, and five greedy probes matched between AR and
MTP loads. The three-trial suite ran at the original model's speed; see
[BENCHMARKS.md](BENCHMARKS.md#huihui-windows-v037).

## Selection and startup

`config/defaults.json` now selects `flash-next-huihui-gufo` through its
Linux-specific `linux_profile`. The global/Windows default also selects `flash-next-huihui-gufo`. Its Windows directory is `C:\Models\Huihui-Qwen3.8-Flash-Next-abliterated-v2`; it was installed and validated there on November 29 (above).

The current native server and dashboard use Huihui with **256K + MTP + vision**.
For subsequent starts after stopping the running instances:

```bash
./linux/start-model.sh
# In another terminal:
./linux/start-dashboard.sh
```

Explicit profile selection overrides the default:

```bash
./linux/start-model.sh --profile flash-next-huihui-gufo
./linux/start-model.sh --profile flash-next-gufo
```

Stop the running model before switching profiles. To restore the original
Linux default, remove `linux_profile` from `config/defaults.json` or set it to
`flash-next-gufo`. The original files remain in `~/ai/models/Qwen3.8-Flash-Next`.

Local evidence is excluded from Git: `logs/linux/huihui-install/` contains the
pinned upstream metadata, download plan and verification status, launch
commands, AR/MTP probes, image/tool results, final API and dashboard snapshots,
and unit-test output. Server logs are in
`logs/linux/flash-next-huihui-gufo/gufo.log`.

## Single-pass speed check

At the user's request, seven speed workloads were run once each, without
repeated measured trials or another 512K audit. All passed with zero cached
prompt tokens, including the 130523-token input. Short-prompt decode rates
were about 40.5 tok/s for English prose, 70.8 for Python and 33.1 for Slovak.
Large-input prefill was about 1731-1846 tok/s. See the
[full single-pass table and limitations](BENCHMARKS.md#huihui-single-pass).
This is an orientation measurement; no three-trial Huihui suite was performed.

## Default API listener for LAN access

At the user's request, the Huihui profile now binds to `0.0.0.0:18080` by
default. This applies at the next server start; the current process was not
restarted for this configuration edit. Local dashboard, smoke and benchmark
clients connect to `127.0.0.1` when the configured listener is `0.0.0.0`.
LAN clients use the host's actual LAN address and model ID
`Huihui-Qwen3.8-Flash-Next-v2`. Firewall rules and the dashboard listener were
not changed by this edit.

A subsequent restart at the user's request activated the wildcard listener.
`ss` confirmed `0.0.0.0:18080`, the API smoke test passed, and readiness was
checked from this host through both `192.168.1.100` and `192.168.1.166`.
UFW was disabled at inspection time. Connectivity from a second LAN machine
has not been independently tested. Evidence: `logs/linux/huihui-install/lan-restart-smoke.json`
and `lan-readiness.json` in the same directory.
