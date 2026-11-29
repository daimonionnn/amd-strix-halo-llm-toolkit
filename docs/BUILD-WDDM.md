# Local Windows WDDM build

This experimental build retains Gufo v0.31.0's model reader and uses the
Windows process GPU budget for Flash-Next memory admission, MTP width selection
and snapshot headroom. Linux keeps the HIP query. This is not an upstream release.

> **Status since 2026-11-29:** no longer the default Windows runtime. Upstream
> Gufo v0.33.0 added the same idea ([#910](https://github.com/gufo-org/gufo/pull/910):
> admission reads the DXGI budget on Windows iGPUs), and the official v0.37.0
> release now runs 256K + MTP + vision here. Upstream also caps admission by
> available host RAM minus 5.5 GiB, which this build does not, so this build is
> kept as runtime `v0.31.0-wddm` for **512K with YaRN** only. It is not being
> ported to newer releases. See [the A/B results](BENCHMARKS.md#flash-next-windows-v037).

## Pinned inputs

- Gufo: `be7bd3be303f6d0f6c24f8ef544d0798b4281684` (v0.31.0).
- Memory helper adapted from jaacMusic/gufo-win v0.5.0,
  `c5e82844260214a9caacda6fc8dc0bb45efac165`,
  `src/core/platform/device_memory.{hpp,cpp}` (MIT).
- Patch: `windows/patches/gufo-v0.31.0-wddm.patch`.
- TheRock gfx1151 10.0.0 SDK SHA256:
  `1293927b06b3b8d4bd7e0265823fb998bc9e0d83c68f33dcfa5d32663b30ce38`.
- vcpkg: `07f4812200df3d3c931c0c8a6081d3b21fe2bf9f` (upstream manifest baseline).
- LLVM OpenMP: `3b5b5c1ec4a3095ab096dd780e84d7ab81f3d7ff` (18.1.8).

## Local layout and rebuilding

Source is isolated in `upstream/gufo-wddm`; the original checkout is unchanged.
The SDK is extracted to `runtime/therock-10.0.0`, vcpkg is in `runtime/vcpkg`,
and the sparse LLVM checkout is in `upstream/llvm-openmp`.
Portable Strawberry Perl 5.42.2.1 is in `runtime/strawberry-perl`; its archive
was verified against the SHA512 pinned by the vcpkg baseline's Perl recipe.
Visual Studio C++ tools, CMake and Ninja must be installed.

Once those prerequisites and the patch are present:

```powershell
.\windows\Build-Gufo-Wddm.ps1
```

The build script applies upstream's MSVC math-header compatibility patch to
the project-local SDK, builds LLVM OpenMP and compiles Gufo. It does not change
the globally installed ROCm SDK, GPU reservation, driver or model files.
Build logs are in `logs/windows/wddm-*.log`.

The build script runs a portable adaptation of upstream's tensorless-shard
regression test (the full upstream reader test uses POSIX APIs). It also checks
that a genuinely truncated header is rejected. The package goes to
`runtime/gufo-v0.31.0-wddm`, with an executable hash and source patch.

After successful build and with no server listening, select it explicitly:

```powershell
.\windows\Start-FlashNext-Unsloth.ps1 -Wddm -Context 131072 -Mtp
```

Stop it with Ctrl+C, or `windows/Stop-Model.ps1 -Wddm` from another terminal.
The Windows default runtime in `config/engines/gufo.json` is now the official
v0.37.0 release, so a launch without `-Wddm` uses that. To run the original
v0.31.0 32K AR fallback:

```powershell
.\windows\Stop-Model.ps1
.\windows\Start-FlashNext-Unsloth.ps1 -Original -Context 32768 -Mtp:$false
```

Use `Stop-Model.ps1 -Original` when stopping that original runtime.

The first successful DXGI query prints `[memory] source=wddm` with raw HIP
free bytes and WDDM local/shared budgets and usage. The adapter is matched by
HIP LUID. If DXGI is unavailable, the helper retains the original HIP behavior.
The budget check remains active; this patch does not force admission or
guarantee that subsequent allocations succeed.

Compilation, model loading, image inference and MTP acceptance must be checked
separately. A configured 128K limit is not proof of a fully populated 128K run.

## Initial hardware probe

The compiled helper successfully matched the HIP adapter and queried DXGI:
118,891,237,376 bytes total WDDM budget, 118,732,963,840 bytes free, versus
106,927,665,152 free bytes from HIP before model loading. No GPU allocation
settings were changed. Evidence: `logs/windows/wddm-probe.log`.

## Verified live results

On November 7, 2026, the packaged `0.31.0-wddm.1` build loaded the existing
UD-Q4_K_XL weights, shared Q8_0 MTP head and BF16 projector in 35.4 seconds.
The running API confirmed a 131072-token context and vision enabled. Startup
confirmed speculative MTP with a draft cap of seven.

At admission HIP returned zero free bytes, while WDDM reported a budget of
118,891,237,376 bytes and usage of 89,108,131,840 bytes. Admission succeeded.

- Text: 228 generated tokens, 46.74 tokens/s, 147 accepted out of 202 draft tokens.
- Vision: correctly identified the red square and blue circle; 8 of 9 draft tokens accepted.
- Portable GGUF regression: unpadded first shard accepted; truncated header rejected.

The initial checks were short functional checks. A subsequent benchmark
completed three uncached 130523-token prompts with MTP and vision enabled;
see [benchmark results](BENCHMARKS.md#flash-next-windows). Initial raw evidence:
`logs/windows/gufo-wddm.stdout.log`, `gufo-wddm-props.json`,
`gufo-wddm-text.json`, `gufo-wddm-vision.json`, and `wddm-build-5.log`.
The executable and patch hashes are in the package's `build-manifest.json`.
