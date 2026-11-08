#!/usr/bin/env bash
# Build pinned Gufo without changing drivers or kernel/firmware settings.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
mode="${1:---nix}"
case "$mode" in
  --nix) command -v nix >/dev/null || { echo 'Nix is required; see linux/README.md.' >&2; exit 1; } ;;
  --native)
    for tool in cmake ninja; do
      command -v "$tool" >/dev/null || { echo "Missing build tool: $tool" >&2; exit 1; }
    done
    ;;
  *) echo 'Usage: build-gufo.sh [--nix|--native]' >&2; exit 1 ;;
esac
source_dir="$project_root/runtime/linux/source/gufo"
readarray -t upstream < <(python3 - "$project_root" <<'PY'
import json, pathlib, sys
c = json.loads((pathlib.Path(sys.argv[1]) / 'config/engines/gufo.json').read_text())['upstream']
print(c['repository'])
print(c['commit'])
print(c['version'].removeprefix('v'))
PY
)
mkdir -p "$project_root/runtime/linux/source"
if [[ ! -d "$source_dir" ]]; then
  git clone "${upstream[0]}" "$source_dir"
  git -C "$source_dir" checkout --detach "${upstream[1]}"
fi
if [[ "$(git -C "$source_dir" rev-parse HEAD)" != "${upstream[1]}" ]] ||
   [[ -n "$(git -C "$source_dir" status --porcelain)" ]]; then
  echo 'Source checkout differs from the pinned clean revision; inspect it before building.' >&2
  exit 1
fi
if [[ "$mode" == --native ]]; then
  prefix="$project_root/runtime/linux/gufo"
  if [[ -L "$prefix" ]]; then
    echo 'The install prefix is a Nix symlink; preserve it before using a native build.' >&2
    exit 1
  fi
  build_dir="$project_root/runtime/linux/build/gufo-native"
  compiler_args=()
  if command -v clang++-rocm >/dev/null; then
    compiler_args=(-DCMAKE_HIP_COMPILER="$(command -v clang++-rocm)")
  elif command -v clang-rocm >/dev/null; then
    compiler_args=(-DCMAKE_HIP_COMPILER="$(command -v clang-rocm)")
  elif [[ -x /usr/lib/rocm/llvm/bin/clang++ ]]; then
    compiler_args=(-DCMAKE_HIP_COMPILER=/usr/lib/rocm/llvm/bin/clang++)
  fi
  cmake -S "$source_dir" -B "$build_dir" -G Ninja \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo -DBUILD_TESTING=OFF -DENGINE_ENABLE_HIP=ON \
    -DGUFO_EXTENSIONS_FROM_LOCK=OFF -DGUFO_EXTENSIONS=qwen38_flash_next \
    -DGUFO_RELEASE_VERSION="${upstream[2]}" \
    -DGUFO_REVISION="${upstream[1]:0:7}" -DCMAKE_INSTALL_PREFIX="$prefix" \
    "${compiler_args[@]}"
  cmake --build "$build_dir" --parallel "${GUFO_BUILD_JOBS:-4}"
  cmake --install "$build_dir"
else
  nix --extra-experimental-features 'nix-command flakes' build \
    "$source_dir#release" --out-link "$project_root/runtime/linux/gufo"
fi
"$project_root/runtime/linux/gufo/bin/gufo" diagnose
