# Linux / Ubuntu

The current Linux default is **Huihui Flash-Next abliterated v2 / UD-Q4_K_XL-V2**,
profile `flash-next-huihui-gufo`, at **256K + MTP + vision**. Text, image, tool
calling and three greedy AR/MTP comparison probes passed. The MTP sidecar is
the pinned original Unsloth shared-Q8_0 predictor, separately recorded and tested.
See [Huihui installation](../docs/HUIHUI.md). The original Unsloth model remains
available via `--profile flash-next-gufo`; the benchmark results below concern
that original model.

Native Gufo v0.31.0 on Ubuntu 26.10 passed text/image checks, the matched
Windows 128K MTP benchmark (including three 130523-token inputs), and the exact
307031-token audit with 512K YaRN capacity. The host uses 1 GiB BIOS UMA,
120 GiB GTT and no crash-kernel reservation. After its benchmark the original server was restored to 128K + MTP + vision.
The later Huihui installation now runs the default 256K profile described above.
See [performance results](../docs/BENCHMARKS.md#flash-next-ubuntu) and
[native validation](../docs/UBUNTU.md). Full 512K input and extended stability
remain untested.
Windows binaries are not used on Linux. The target is the same Ryzen AI Max+ 395,
Radeon 8060S (`gfx1151`) and 128 GiB RAM.

Launch the local web dashboard with `bash linux/start-dashboard.sh`.
It uses a separately running Gufo server for chat and global metrics, with
procfs/amdgpu sysfs for hardware readings. See the [dashboard guide](../docs/DASHBOARD.md).

Run commands from the project root. Requires Bash, Git and Python 3.10+.
Model downloads require `uv`, which runs the pinned Hugging Face client with
Python 3.12. See the [official uv installation guide](https://docs.astral.sh/uv/getting-started/installation/).
Check system dependencies and GPU access against the actual Ubuntu version.

## First steps on Ubuntu

```bash
bash linux/diagnose.sh
python3 -m unittest discover -s tests -v
bash linux/start-gufo.sh --dry-run
```

Diagnostics only read host state and write to `logs/linux/`. Check Ubuntu and
kernel versions, `/dev/kfd`, render devices, user groups, firmware UMA reservation
and available memory. Do not automatically apply TTM, GRUB or BIOS settings
based on the Windows results.

## Native build on Ubuntu 26.10

Ubuntu 26.10 ships ROCm 10.0 and the AMD compiler under
`/usr/lib/rocm/llvm/bin/`. Install the user-space libraries from Ubuntu's
repositories, then build the pinned Gufo commit:

```bash
bash linux/install-dependencies-ubuntu.sh
bash linux/build-gufo.sh --native
```

The dependency installer uses sudo for packages only. It does not install DKMS,
change BIOS/GRUB/TTM settings or reboot. It is restricted to Ubuntu 26.10;
package names and compiler paths must be checked separately on other releases.
The build itself runs as the ordinary user, with four jobs by default
(`GUFO_BUILD_JOBS` overrides this). Source stays clean under
`runtime/linux/source/gufo`, build files under `runtime/linux/build/gufo-native`,
and the installation under `runtime/linux/gufo`. The native build explicitly
selects the `qwen38_flash_next` extension, including its MTP and vision code.
An existing Nix installation
symlink is rejected rather than overwritten.

Ubuntu's packages are distinct from the ROCm 10.1 toolchain pinned by the
upstream Nix flake. Record exact installed versions and actual GPU results;
a successful compile or `rocminfo` does not establish model correctness.

If a regional Ubuntu mirror drops large ROCm library downloads, use another
Ubuntu mirror and verify packages against the signed APT index. Do not mix
packages intended for another Ubuntu release.

## Building Gufo with Nix

The prepared build uses Nix and the upstream `flake.lock`; it does not install
system ROCm or change host settings. Nix must already be installed.
See [Nix installation](https://nixos.org/download/).

```bash
bash linux/build-gufo.sh
```

The script clones Gufo into `runtime/linux/source/gufo`, checks out the exact
v0.31.0 commit from `config/engines/gufo.json` and builds `#release`.
The resulting binary is `runtime/linux/gufo/bin/gufo`.
Existing source modifications are not overwritten. The upstream flake may ask
to accept its binary cache configuration; the script does not accept it automatically.

Read the [upstream build requirements](https://github.com/gufo-org/gufo/blob/v0.31.0/README.md#build-from-source)
before installing Nix or testing the GPU. The native Ubuntu workflow is
implemented above; a Podman workflow is not implemented.
Use `--binary /absolute/path/to/gufo` to launch an existing binary instead.

## Weights and startup

The default Huihui directory and sources are documented in [HUIHUI.md](../docs/HUIHUI.md).
For the original `flash-next-gufo` profile, the directory is
`~/ai/models/Qwen3.8-Flash-Next`, configured in its Linux overlay. Select another model/engine
with `bash linux/start-model.sh --profile <profile-key>`; see
[profiles and engines](../docs/ARCHITECTURE.md).
Existing GGUF weights can be transferred from Windows without conversion.
Preserve the `UD-Q4_K_XL/` and `MTP/` subdirectories. For NTFS mounted on Ubuntu,
use its actual mount path rather than `D:\...`; WSL has its own mount paths.

```bash
# Download only if weights have not been transferred:
bash linux/download-model.sh
bash linux/verify-model.sh --sha256
bash linux/start-gufo.sh
# In a second terminal:
bash linux/test-api.sh
```

Example with transferred weights:

```bash
bash linux/verify-model.sh --model-directory /mnt/data/Models/Qwen3.8-Flash-Next --sha256
bash linux/start-gufo.sh --model-directory /mnt/data/Models/Qwen3.8-Flash-Next
```

The server runs in the foreground; stop it with Ctrl+C.
API: `http://127.0.0.1:18080/v1`. The default Huihui model ID is
`Huihui-Qwen3.8-Flash-Next-v2`; the original profile uses `Qwen3.8-Flash-Next`.
The default profile uses 256K with MTP enabled. The original model’s latest benchmark
used 128K with MTP; changing the profile does not reconfigure that process.
Use `--context 32768 --no-mtp` to reproduce the original 32K AR baseline.
After a successful GPU test and memory measurements:

```bash
bash linux/start-gufo.sh --mtp
# Stop the previous server before trying a larger context:
bash linux/start-gufo.sh --mtp --context 131072
```

Launching with 128K capacity does not validate a fully populated 128K context.
See [HANDOFF.md](../docs/HANDOFF.md) and [TESTING.md](../docs/TESTING.md)
for the remaining tests and suggested order of work.
