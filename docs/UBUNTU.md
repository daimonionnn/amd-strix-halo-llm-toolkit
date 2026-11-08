# Native Ubuntu validation

Host observed on November 8, 2026: Ubuntu 26.10, Linux 7.3.0-10-generic,
AMD Ryzen AI Max+ 395 / Radeon 8060S (`gfx1151`). This is native Linux,
not a Windows or WSL result.

## Model transfer

The six manifest artifacts were copied from
`/run/media/matt/Kingston/Models/Qwen3.8-Flash-Next` to
`/home/matt/ai/models/Qwen3.8-Flash-Next`. All six destination SHA256 hashes
passed, including the fourth shard's actual contents. Total: 115028765978 bytes
including MTP and vision. Backup files and the historical Windows link were
not copied. The Linux profile now defaults to `~/ai/models/Qwen3.8-Flash-Next`.

Evidence: `logs/linux/model-transfer.log` and
`logs/linux/model-verification.txt` (local and excluded from Git).

## Native ROCm installation

Installed user-space libraries from Ubuntu 26.10 repositories, retaining the
existing kernel driver. No DKMS, BIOS, boot parameter or reboot changes.
Ubuntu labels the stack ROCm 10.0; the installed compiler reports HIP 7.15.0
and Clang 23.0.0rocm7.14. Preserve these actual version strings rather than
inferring the HIP version from the distribution's package label.

| Package | Observed version |
| --- | --- |
| clang-rocm, hipcc-rocm | 10.0+dfsg-0ubuntu1 |
| libamdhip64-7 | 10.0-0ubuntu3 |
| libhsa-runtime64-1 | 10.0+dfsg-0ubuntu2 |
| libhipblas3, librocblas5 | 10.0-0ubuntu1 |
| libhipblaslt1 | 10.0+dfsg-0ubuntu1 |

The regional mirror interrupted two large library downloads. Copies from the
Ubuntu archive were verified against APT's SHA512 package metadata before
installation. This does not require adding AMD repositories for another Ubuntu
release. Reproduction: [Linux setup](../linux/README.md#native-build-on-ubuntu-2610).

`rocminfo` identified `gfx1151`. A 256 MiB HIP managed allocation, GPU fill and
synchronization passed. That small probe is not model inference validation.

The initial full-extension build encountered an Ubuntu `librocwmma-dev`
packaging issue: `rocwmma.hpp` includes `internal/accessors.hpp`, but the package
does not contain that header. The failure occurred in the DeepSeek extension.
The toolkit's native build selects the upstream `qwen38_flash_next` extension
explicitly, including its MTP and vision paths. The Gufo source revision remains
unchanged. The original failure log is preserved at `logs/linux/native-build.log`.

## Initial memory state

| Reading | Value |
| --- | --- |
| OS-visible system RAM | 61.43 GiB |
| amdgpu VRAM total | 64.00 GiB |
| amdgpu GTT total | 30.72 GiB |
| TTM pages_limit | 8052011 pages |
| HIP total memory | 64.00 GiB |

VRAM, GTT and available physical memory are different readings. Their totals
must not be treated as a guaranteed single allocation budget. Increasing a
GTT limit does not alter the firmware carve-out. Current APU kernels cap GTT
to OS-visible physical RAM; a 120 GiB GTT request cannot expose 120 GiB of
system memory while a 64 GiB BIOS carve-out leaves the OS only 61.43 GiB.

AMD recommends a small BIOS reservation and larger dynamic GTT mappings for
large AI workloads. Any such experiment requires an explicit maintenance step
and fresh measurements after boot. No reboot or firmware change is performed
by the toolkit. A BIOS reservation change also affects Windows; the recorded
Windows results used the previous reservation and do not validate a new one.

Sources: [AMD memory guidance](https://rocm.docs.amd.com/en/latest/reference/system-optimization/rdna3-5.html),
[kernel GTT cap](https://linux.googlesource.com/linux/kernel/git/torvalds/linux.git/+/1c915d6007fab5b87a8c2516dfd37dd614875f9c/drivers/gpu/drm/amd/amdgpu/amdgpu_ttm.c),
[Ubuntu ROCm packages](https://documentation.ubuntu.com/release-notes/26.10/).

## Shared tools

The native host ran 17 unit tests: 16 passed, one Windows parity test skipped.
Bash syntax checks passed. The default launcher resolved the model and binary
paths correctly from `/tmp`. The dashboard's `/api/state` returned real procfs
and amdgpu sysfs readings, including CPU, available RAM, GPU utilization,
VRAM use and GTT use. Unavailable physical-RAM capacity remains null.

Evidence: `logs/linux/unit-tests.txt`, `logs/linux/launch-dry-run.txt`,
`logs/linux/host-diagnose.txt`, `logs/linux/rocminfo.txt` and
`logs/linux/dashboard-state-before-model.json`.

## Native build and first model-load attempt

Gufo v0.31.0 (`be7bd3be303f6d0f6c24f8ef544d0798b4281684`) built and installed
successfully with the explicit Flash-Next extension. Build provenance and binary
SHA256 are recorded in `config/builds/gufo-linux-native.json`.

`gufo diagnose` returned PASS. Some upstream diagnostic fields are unsuitable
as runtime provenance here: ROCm 7.2.3 is a source fallback when `rocm-core`
metadata is absent, and sysfs reports 20 CUs while `rocminfo` reports 40 CUs.
Use the actual package/compiler identities and ROCm probe retained above.

The first real model-load attempt used 32K, one session, MTP off, vision on
and a transient user systemd unit with `MemoryMax=48G`, `MemorySwapMax=0` to
protect the desktop. The unit reached 51539607552 bytes and terminated with
`Result=oom-kill` during loading. No ready API or generated answer was obtained.
This is a failure under that explicit host-memory limit; it does not prove
exhaustion of the machine's full 128 GiB. The server is stopped.

Evidence: `logs/linux/native-build-flash-next.log`,
`logs/linux/gufo-diagnose.txt`, `logs/linux/gufo-32k-validation.log`,
`logs/linux/gufo-32k-unit-result.txt`, `logs/linux/gufo-32k-unit-journal.txt` and
`logs/linux/api-readiness-after-load.json`. MTP, vision correctness and long
contexts remain unvalidated on Linux.

## Requested 120 GiB GTT configuration

At the user's explicit request, installed `linux/grub/90-halo-gtt.cfg` as
`/etc/default/grub.d/90-halo-gtt.cfg` and regenerated GRUB successfully.
It appends only `ttm.pages_limit=31457280` for the observed 4096-byte page size.
It does not change the BIOS carve-out, force a pool allocation, disable IOMMU
or add the deprecated `amdgpu.gttsize` parameter. A copy of the original main
GRUB defaults is in `logs/linux/grub-before-gtt`; the main file was not edited.
The generated menu retained Windows Boot Manager entries.

**Configured next boot:** 120 GiB GTT cap. **Current live state:** unchanged
64 GiB VRAM / 30.72 GiB GTT / 61.43 GiB OS-visible RAM. No reboot was performed.
For a large dynamic GTT, the user must reduce the firmware UMA reservation
(for example to 512 MiB, following AMD guidance) and reboot manually. A 120 GiB
cap is not a guarantee that every workload can allocate that much; the OS,
CPU buffers, graphics desktop and application caches still need RAM.

After reboot, first run `bash linux/diagnose.sh` and check actual OS-visible
RAM and GTT, then run `bash linux/start-model.sh`. In another terminal run
`bash linux/test-api.sh` and `bash linux/start-dashboard.sh`. Start with the
32K AR baseline; validate MTP and larger contexts separately. Do not repeat the
48 GiB cgroup limit on a newly enlarged memory configuration.

To undo only this boot configuration:

```bash
sudo rm /etc/default/grub.d/90-halo-gtt.cfg
sudo update-grub
# Reboot manually when ready to restore the previous TTM default.
```

## Kdump reservation disabled at the user's request

On November 8, 2026, the live crash-kernel reservation was confirmed as
1073741824 bytes (1 GiB). Installed `linux/grub/zz-halo-no-kdump.cfg` under
`/etc/default/grub.d/` to remove `crashkernel=` from the generated boot arguments
while preserving the 120 GiB TTM limit. Set `USE_KDUMP=0` in
`/etc/default/kdump-tools`, stopped the service and unloaded the crash kernel.
No reboot was performed. The live 1 GiB reservation remains until reboot;
with the same BIOS reservation, OS-visible RAM should rise from about
61.43 GiB to 62.43 GiB after boot. Kernel crash-dump capture is disabled.

GRUB syntax and all generated kernel entries were checked: no `crashkernel=`
arguments remain, and normal boot entries retain `ttm.pages_limit=31457280`.
Backups of the original kdump settings are under
`/var/backups/halo-kdump-20261108T172225Z/`. Evidence:
`logs/linux/kdump-disable.txt` and `logs/linux/kdump-verification.txt`.
To restore kdump, restore `/etc/default/kdump-tools` from that backup, remove
only `/etc/default/grub.d/zz-halo-no-kdump.cfg`, run `sudo update-grub` and
reboot manually. The distribution's original `kdump-tools.cfg` was preserved.

## Successful validation after the user's BIOS change and reboot

Later on November 8, 2026, the user set BIOS UMA to 1 GiB (the lowest available
option) and rebooted. Live checks confirmed 1 GiB VRAM, 120 GiB GTT,
approximately 124.45 GiB OS-visible RAM, and zero crash-kernel reservation.
The boot command line contains `ttm.pages_limit=31457280` and no `crashkernel=`.
This supersedes the earlier pending-boot state recorded above.

The unchanged native binary loaded the default profile successfully:
32768 context tokens, one session, speculation off, vision enabled and a
2 GiB host cache. Loading completed in 14973 ms. The engine reported
84320 MiB device memory used out of 122880 MiB at load completion and
36859 MiB host memory available. These are runtime accounting readings,
not a sum of distinct physical memory pools.

The shared API smoke test returned `Hello` and validated readiness and model
identity. The image smoke test returned `Left to right: red square, blue circle.`
The dashboard is running on port 18081 and its state reports an active upstream
connection. The model API is running on port 18080. No system startup service
was installed; the processes were launched for this session.

Evidence: `logs/linux/post-uma-1g/diagnose.txt`, `server-console.log`,
`smoke-response.json`, `vision-response.json`, `vision-shapes.png`, `props.json`,
`slots.json` and `dashboard-state.json`. All paths in this paragraph are under
`logs/linux/post-uma-1g/`. Earlier failed runs remain preserved.

This validates short native Linux text and image inference at 32K capacity.
A filled 32K context, MTP, larger contexts and extended stability remain untested.
The running server retains the validated 32K AR baseline.

## Matched Windows performance tests

At the user's request on November 8, 2026, the native server was relaunched
with 131072 context tokens, MTP draft cap seven and vision. The shared text and
image checks passed. The unchanged benchmark suite then completed all 21
measured requests (three per workload), including three uncached 130523-token
inputs. All 24 requests including calibration matched the archived Windows
JSON payloads exactly. The 512K/YaRN experiment then replayed the original
307031-token Windows request unchanged and passed all three audit-code checks.

Reviewed rates, comparison caveats and evidence paths:
[128K benchmark](BENCHMARKS.md#flash-next-ubuntu) and
[512K/307K replay](BENCHMARKS.md#flash-next-512k-ubuntu).
Original Windows logs were accessed from a read-only-mounted Kingston partition
and copied to ignored `logs/windows-reference/` for reproducibility.

After the tests, the live server was restored to **128K + MTP + vision** and
passed the short API check. The on-disk Linux profile still selects **32K AR**;
these experiment overrides do not change configured defaults. No BIOS, boot,
driver or power parameters were changed during benchmarking. Full 512K input,
extended stability and broader model-quality qualification remain untested.

## Default Linux context changed to 256K

Later on November 8, 2026, the user requested the same configured 256K context
for Linux as for Windows. The Linux profile now selects 262144 tokens; its
MTP setting remains false. The live server was not restarted and still uses
131072 tokens with MTP and vision. The new 256K AR combination has not yet
been loaded or benchmarked. Reproduce the earlier baseline explicitly with
`bash linux/start-model.sh --context 32768 --no-mtp`.

## Default Linux MTP enabled

At the user's subsequent request, the Linux profile now enables MTP with draft
cap seven. The configured default is 256K + MTP + vision, matching Windows.
The matched performance tests used MTP enabled, as did the 512K/307K audit.
The live server remains 128K + MTP + vision; this configuration-only edit did
not restart it or separately validate the 256K launch combination.

## Huihui installed as an additional model and Linux default

Later on November 8, 2026, the requested Huihui abliterated v2 model was
installed as a separate pinned model/profile. All six artifact hashes passed,
including the original Unsloth MTP predictor with separately recorded source.
AR and MTP both loaded at 256K; text, image and required tool-call checks passed.
All three short greedy MTP continuations matched AR. The live server and
dashboard now select `flash-next-huihui-gufo` through `linux_profile` in defaults;
Windows retains the original global profile. See [HUIHUI.md](HUIHUI.md) for full
provenance and limits. Earlier performance numbers remain original Unsloth
results and do not qualify Huihui's speed or broad quality.
