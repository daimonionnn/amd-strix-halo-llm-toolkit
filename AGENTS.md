# Project handoff

This repository configures local inference on one 128 GiB AMD Strix Halo machine.
Read README.md, the relevant platform README and docs/HANDOFF.md before changes.

- Write all project documentation, code comments, scripts, UI text, messages and
  default/test prompts in English. Preserve original user content and historical
  runtime evidence rather than translating recorded model responses or logs.

- Keep Windows-specific code in windows/ and Linux-specific code in linux/.
- The local web dashboard is common/dashboard.py with buildless assets in gui/.
  Read docs/DASHBOARD.md before changing telemetry. Preserve direct Gufo clients:
  monitor global /metrics and /slots without requiring them to use our chat proxy.
  Keep phase rates distinct from interval rates and missing sensors distinct from zero.
- Keep model identity, file hashes and platform settings in config/ and models/.
- Config layout: config/models for model identity/artifacts; config/engines for
  engine provenance/binaries; config/profiles for model-engine combinations with
  Windows/Linux overrides; config/defaults.json selects the default profile.
  Keep engine-specific CLI translation in common/engines. Do not add untested
  engine/model entries with guessed revisions, filenames or capabilities.
  See docs/ARCHITECTURE.md. Existing Gufo scripts are compatibility entry points.
- Shared Python tools must use the standard library and run on Python 3.10+.
- Windows now uses the local v0.31.0 WDDM build: 128K, MTP (draft cap seven)
  and vision loaded and passed text/image checks. Three uncached synthetic
  130523-token prompts also completed; see docs/BENCHMARKS.md#flash-next-windows-baseline.
  See docs/BUILD-WDDM.md for build evidence and reproduction.
  Preserve the original v0.31.0 runtime and 32K AR fallback. Linux GPU support
  remains unvalidated. Always distinguish configured defaults from live state.
- The Windows Flash-Next fourth shard is now a native file symbolic link from
  D: to C:/Models/Qwen3.8-Flash-Next/ngram/ on the Samsung 980 PRO. Its original
  D: file is retained with a .kingston-backup suffix. Other artifacts remain on
  D:. File verification must check the opened target length, not link length.
  See docs/BENCHMARKS.md#flash-next-windows-ssd-before-after. Do not assume this Windows link works on Linux.
- Do not move or commit runtime binaries, model weights, downloads or raw logs.
  The current Windows server may be using the ignored root runtime/ directory.
- Resolve project paths from script locations, not the caller's working directory.
- Keep Gufo and model revisions pinned. Preserve evidence for failed runs.
- Never claim Linux GPU tests from Windows/WSL CPU checks or a dry run.
- Do not change BIOS, driver allocation, GRUB/TTM parameters or reboot as part
  of routine setup. Diagnose the actual host before proposing those changes.
- Run python -m unittest discover -s tests -v after shared behavior changes.
  Check PowerShell/Bash syntax for affected launchers; run the short API smoke
  test when the existing server is available. Avoid rehashing 114 GB or reloading
  the model for documentation/path-only changes.
