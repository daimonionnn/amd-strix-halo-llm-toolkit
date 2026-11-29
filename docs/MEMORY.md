# Windows memory accounting investigation

Update: a local v0.31.0 build combining the current GGUF reader and WDDM
accounting successfully loaded 128K + MTP + vision with unchanged GPU settings.
Text and image checks passed with active MTP acceptance. Full 128K occupancy
remains untested. See [BUILD-WDDM.md](BUILD-WDDM.md). The older experiments
below explain how the issue was isolated.

## Corrected conclusion

The failed 128K + MTP + vision launch does not prove that physical RAM is
insufficient. It failed Gufo's admission check, before allocating the session.
Gufo v0.31.0 computes session capacity from `hipMemGetInfo` free memory minus
deferred scratch. The failed run reported zero available capacity and a
5272146260-byte (4.9 GiB) session claim.

Windows still reports substantial free system RAM. The dashboard uses PDH
dedicated/shared GPU accounting; this is not the same source as HIP's estimate.
The Windows `jaacMusic/gufo-win` project documents a matching HIP bug: memory
beyond the dedicated carve-out is counted twice. Its Windows implementation
uses DXGI `QueryVideoMemoryInfo` to calculate available WDDM budget instead.
The tagged v0.5.0 source includes this implementation and uses it in the
inference backend's resource claims.

This makes a runtime accounting problem a credible explanation. Whether this
exact machine can sustain the requested configuration still needs a live test.
Increasing VGM to 96 GB may improve allocation behavior and performance, but
has not been demonstrated to be necessary for capacity here. Do not change
BIOS or driver allocation merely because the original admission check failed.

## Prepared corrected build

- Repository: https://github.com/jaacMusic/gufo-win
- Release: v0.5.0, November 2, 2026
- Commit: `c5e82844260214a9caacda6fc8dc0bb45efac165`
- Asset: `gufo-windows-v0.5.0.zip`
- SHA256: `979a3bdc56656f8e11c59bacadd5f3b42b4d4300a2463ece02906fe96657516c`
- Local executable: `runtime/gufo-win-v0.5.0/gufo-windows-v0.5.0/bin/gufo.exe`

The asset was downloaded, verified against GitHub's asset digest and extracted
separately. `--help` and GPU diagnosis ran. This build labels its version
`development` and some general host diagnosis fields are incorrect on Windows;
the release/commit/archive identity above is the reliable provenance.
It has not loaded the model here yet. The original binary and profile selection
were preserved. Automatic approval review blocked the attempted stop/restart
for the live experiment with the reason "blocked by policy".

## Failed manual experiment: GGUF reader compatibility

The user ran this command on November 7, 2026. The v0.5.0 executable failed
immediately with `Failed to open GGUF: Malformed or truncated GGUF`, before
session admission. Do not repeat this command as a working solution.

The first target shard is a 10,946,618-byte GGUF v3 file with zero tensors and
67 metadata entries. The v0.5.0 reader requires padding to the data alignment
even for tensorless files. The official v0.31.0 reader explicitly accepts
unpadded metadata-only shards. This is a concrete reader compatibility issue
consistent with the error; it is not evidence of insufficient VRAM or a reason
to download the weights again. A candidate needs both the current GGUF reader
and corrected Windows memory accounting before the capacity test can proceed.

The command below is retained as the failed experiment's configuration.

Run only when the current server is idle. The corrected build has a different
cache option (`--cache-ram-gb`), so do not reuse all v0.31.0 arguments verbatim.
From PowerShell 7 in the project root:

```powershell
.\windows\Stop-Model.ps1
& .\runtime\gufo-win-v0.5.0\gufo-windows-v0.5.0\bin\gufo.exe serve llm `
  --model D:\Models\Qwen3.8-Flash-Next\UD-Q4_K_XL\Qwen3.8-Flash-Next-UD-Q4_K_XL-00001-of-00004.gguf `
  --mtp-model D:\Models\Qwen3.8-Flash-Next\MTP\mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf `
  --mmproj D:\Models\Qwen3.8-Flash-Next\mmproj-BF16.gguf `
  --served-model-name Qwen3.8-Flash-Next --host 127.0.0.1 --port 18080 `
  --context 131072 --sessions 1 --speculative mtp --draft-tokens 7 `
  --prefill-chunk 4096 --prefill-batch 4096 --cache-ram-gb 2 `
  --think on --temperature 1 --top-p 0.95 --top-k 20 --min-p 0 --repeat-penalty 1
```

This runs in the foreground; stop the experiment with Ctrl+C. The normal
Stop-Model helper intentionally trusts only the configured runtime binaries.
Use another terminal to inspect `/props` and `/slots`, then run the text and
vision checks. A full 128K context and MTP draft acceptance also need testing;
successful startup alone is insufficient. The dashboard's global API metrics
still work, but detailed experiment history needs its stderr saved and passed
to the dashboard with `--log-file`.

To restore the known working server after stopping the experiment:

```powershell
.\windows\Start-FlashNext-Unsloth.ps1 -Context 32768 -Mtp:$false
```

## Sources

- [Windows fork memory notes](https://github.com/jaacMusic/gufo-win/blob/v0.5.0/docs/WINDOWS.md#memory)
- [Tagged WDDM accounting implementation](https://github.com/jaacMusic/gufo-win/blob/v0.5.0/src/core/platform/device_memory.cpp)
- [Original resource-claim implementation](https://github.com/gufo-org/gufo/blob/v0.31.0/src/models/qwen38_flash_next/runner.cpp)
- [AMD HIP memory API caveats](https://rocm.docs.amd.com/projects/HIP/en/latest/doxygen/html/group___memory.html)
