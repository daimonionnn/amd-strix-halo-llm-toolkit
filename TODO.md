# TODO

Planned work only. These entries do not register untested engines or models,
install software, or change the running server.

## Gufo v0.37.0 on Ubuntu

- [ ] Build it beside the validated binary: `bash linux/build-gufo.sh --native --release v0.37.0`
      (installs to `runtime/linux/gufo-v0.37.0/`). Record compiler and package versions in a new `config/builds/` manifest.
- [ ] Add a `v0.37.0` Linux runtime entry (without `legacy_cli`) and run the 32K AR, 128K MTP and 256K checks, text and image.
- [ ] Replay the matched 128K suite and the 307K audit at 512K YaRN against the v0.31.0 results; check whether the Linux admission path behaves like Windows' host-RAM margin.
- [ ] Select it as the Linux `runtime` only after those pass.

## Huihui on Windows

- [x] Download the default profile's weights to `C:\Models\Huihui-Qwen3.8-Flash-Next-abliterated-v2` and verify all hashes (2026-11-29; evidence in `logs/windows/huihui-install/`).
- [x] Run text, image, tool-call and AR/MTP parity checks on v0.37.0 at 256K, then the benchmark suite (2026-11-29; [results](docs/BENCHMARKS.md#huihui-windows-v037)).
- [ ] Evaluate refusal behavior and answer quality against the original model; only single probes exist so far.

## Windows runtime follow-ups

- [ ] Re-run the 512K / 307K audit on v0.37.0 once upstream allows a smaller host margin, or confirm the refusal and its numbers.
- [ ] Track the ~0.1 s longer TTFT on short prompts in v0.37.0 against later releases.

## Optional LlamaStash integration

- [ ] Evaluate and pin a suitable [LlamaStash](https://github.com/llamastash/llamastash) release.
- [ ] Generate its Gufo configuration from the toolkit's model, engine and profile definitions so paths, context, MTP and vision have one source of truth.
- [ ] Preserve standalone launchers and direct Gufo API access. Keep dashboard monitoring on Gufo's global metrics and slots.
- [ ] Validate startup, readiness, shutdown, model identity, streaming, cancellation, image requests and model switching within actual memory limits.
- [ ] Compare direct Gufo requests with requests through the LlamaStash proxy, including TTFT and decode throughput.

## Halogen with Qwen3.8 Flash-Next

- [ ] Verify the upstream project, pin its revision and identify supported platform runtimes and model artifacts before adding registry entries.
- [ ] Implement a Halogen engine adapter and a separate Flash-Next profile using the existing verified weights where compatibility is confirmed.
- [ ] Validate text, vision and speculative decoding where supported; record unsupported capabilities explicitly.
- [ ] Integrate actual Halogen API and telemetry behavior with smoke tests, benchmarks and the dashboard.
- [ ] Replay the Gufo/Windows comparison workloads with matched prompts, sampling, output lengths, context and cache policy where supported, including three-trial generation/prefill tests and the long-context audit where supported.
- [ ] Record memory use, load time, correctness checks, throughput and failures separately for each tested platform. Preserve the working Gufo configuration.

## Qwen3.8 27B

- [ ] Select and verify the exact model repository, revision, quantization, filenames and hashes; identify vision and draft-model artifacts only where supported.
- [ ] Confirm engine compatibility and include the required model extension in the Linux build; the current native binary selects only Flash-Next.
- [ ] Add the verified model manifest and separate model-engine profiles with Windows/Linux settings.
- [ ] Run text and image smoke tests where supported, then validate speculative decoding with the engine's actual supported method.
- [ ] Benchmark generation, prefill, context capacity and memory use with reproducible settings; compare applicable workloads with Flash-Next.
- [ ] Validate switching between 27B and Flash-Next, including memory release and dashboard model identity.
