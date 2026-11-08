# Ngram SSD comparison

Latest follow-up: [instrumented Kingston/Samsung/Kingston sequence](BENCHMARKS.md#flash-next-windows-ssd-aba).
The fresh runs did not reproduce the original Samsung slowdown.

The requested experiment changes the disk serving the Flash-Next ngram table,
then repeats the existing generation and uncached prefill benchmark suite.

Completed results: [Kingston versus Samsung](BENCHMARKS.md#flash-next-windows-ssd-before-after). All three
trials at every size passed, including 130523-token prompts. All 24 request
bodies and output texts match the original suite. No overall speed improvement
was observed; the C: placement remains active.

Windows identifies C: as Samsung SSD 980 PRO 2TB (disk 0), and D: as
KINGSTON OM8TAP42048K1-A00 (disk 1). The Samsung model is the Windows-reported
980 PRO rather than the initially described 990 PRO.

The fourth UD-Q4_K_XL shard contains the ngram table. The 28,800,138,432-byte
GGUF has been copied from its original D: path to:

```text
C:\Models\Qwen3.8-Flash-Next\ngram\Qwen3.8-Flash-Next-UD-Q4_K_XL-00004-of-00004.gguf
```

The copy matches manifest SHA256:
`5de8b5dbf89409acc39468decafd4a4a95b13c29d88a14b0356107897829ec36`.
Evidence: `logs/windows/ngram-samsung-copy.json`.

## Active placement

The user activated the link from an elevated PowerShell window. The server
has been restarted with the same profile and executable. Opening the original
D: filename now resolves through `GetFinalPathNameByHandle` to the C: copy;
the opened file length is 28,800,138,432 bytes. Evidence:
`logs/windows/ngram-samsung-placement.json` and `gufo-samsung.stdout.log`.

Windows required administrator privileges to create this native file link.
Automatic approval review rejected the automated elevated helper launch with
"blocked by policy", so the user performed activation manually.

The initial activation commands, already completed, were:

```powershell
.\windows\Stop-Model.ps1 -Profile flash-next-gufo
.\windows\Link-NgramToSamsung.ps1
```

The helper checks the destination's verified-copy record and length, preserves
the original D: file with a `.kingston-backup` suffix, and links the original
filename to C:. If link creation fails, it restores the original filename.
It writes status to `logs/windows/ngram-samsung-link.json`. Other weight
files and the model profile retain their current paths.

The Windows file verifier opens each artifact to check its target length:
PowerShell's `FileInfo.Length` reports zero for this symbolic link, which is
not the length of the actual GGUF. Manifest filenames and hashes are unchanged.

After activation, start the same profile and repeat:

```powershell
.\windows\Start-Model.ps1 -Profile flash-next-gufo
# Another terminal after the server is ready:
.\runtime\uv\uv.exe run --no-project --python 3.12 python common/benchmark.py --profile flash-next-gufo
```

Compare against `logs/benchmarks/20261107T192242Z/` and
[the original benchmark report](BENCHMARKS.md#flash-next-windows-baseline): three 768-token
generation trials each for prose, code and Slovak, then three prefill trials
each at 21, 4230, 32654 and 130523 input tokens. Preserve request bodies and
server settings when comparing.

Windows uses cached overlapped ngram reads, and Gufo also maintains a row
cache. This application benchmark therefore measures the resulting workload
performance, not raw SSD latency. Prompt-cache disabling does not disable
these ngram or operating-system file caches. Hash verification and model
loading also affect cache state; a before/after result alone cannot attribute
small differences exclusively to the SSD.
