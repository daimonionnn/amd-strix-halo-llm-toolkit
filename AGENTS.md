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
  See docs/ARCHITECTURE.md. Start/Stop/Test-Model.ps1 and start-model.sh are the
  generic scripts; per-model launchers fix one profile.
- Shared Python tools must use the standard library and run on Python 3.10+.
- Engine releases and named runtimes live in config/engines/gufo.json. Windows
  defaults to the official Gufo v0.37.0 release: 256K + MTP + vision and a
  258K-token prompt passed; see docs/BENCHMARKS.md#flash-next-windows-v037.
  Preserve the v0.31.0-wddm runtime (only Windows runtime validated at 512K
  YaRN, docs/BUILD-WDDM.md) and the original v0.31.0 32K AR fallback. Linux
  defaults to the validated native v0.31.0 build; v0.37.0 is pinned but not
  built or tested there. Mark runtimes older than v0.32.0 `legacy_cli`.
  Always distinguish configured defaults from live state.
- Resolve model locations from the selected profile. File verification must
  check the opened target length, not link length. Do not assume Windows
  drive-letter links work on Linux.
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
