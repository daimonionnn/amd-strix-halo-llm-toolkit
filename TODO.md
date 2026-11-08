# TODO

Planned work only. These entries do not register untested engines or models,
install software, or change the running server.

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
