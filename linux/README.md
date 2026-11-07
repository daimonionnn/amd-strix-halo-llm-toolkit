# Linux / Ubuntu: prepared for further implementation

Native Ubuntu Gufo inference and GPU operation have not yet been validated.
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

## Building Gufo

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
before installing Nix or testing the GPU. Native ROCm and Podman workflows may
be added later; this toolkit does not implement them yet.
Use `--binary /absolute/path/to/gufo` to launch an existing binary instead.

## Weights and startup

The default directory is `~/models/Qwen3.8-Flash-Next`, configured in the Linux
overlay of `config/profiles/flash-next-gufo.json`. Select another model/engine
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
API and model ID match Windows: `http://127.0.0.1:18080/v1`, `Qwen3.8-Flash-Next`.
The default profile uses 32K with MTP off for a comparable baseline.
After a successful GPU test and memory measurements:

```bash
bash linux/start-gufo.sh --mtp
# Stop the previous server before trying a larger context:
bash linux/start-gufo.sh --mtp --context 131072
```

Launching with 128K capacity does not validate a fully populated 128K context.
See [HANDOFF.md](../docs/HANDOFF.md) and [TESTING.md](../docs/TESTING.md)
for the remaining tests and suggested order of work.
