#!/usr/bin/env bash
# Build a pinned Gufo release without changing drivers or kernel/firmware settings.
#
# Without --release, builds the selected Linux runtime from config/engines/gufo.json
# into its configured prefix. Any other pinned release goes to its own prefix,
# runtime/linux/gufo-<release>, so a validated binary is never replaced by an
# unvalidated one.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
usage='Usage: build-gufo.sh [--nix|--native] [--release vX.Y.Z]'
mode=--nix
release=
while (($#)); do
  case "$1" in
    --nix|--native) mode="$1" ;;
    --release) release="${2:?$usage}"; shift ;;
    --release=*) release="${1#--release=}" ;;
    *) echo "$usage" >&2; exit 1 ;;
  esac
  shift
done
case "$mode" in
  --nix) command -v nix >/dev/null || { echo 'Nix is required; see linux/README.md.' >&2; exit 1; } ;;
  --native)
    for tool in cmake ninja; do
      command -v "$tool" >/dev/null || { echo "Missing build tool: $tool" >&2; exit 1; }
    done
    ;;
esac

# Prints: repository, commit, version without "v", install prefix (relative).
pinned="$(python3 - "$project_root" "$release" <<'EOF'
import json, pathlib, sys
engine = json.loads((pathlib.Path(sys.argv[1]) / "config/engines/gufo.json").read_text())
linux = engine["platforms"]["linux"]
release = sys.argv[2] or linux["runtimes"][linux["runtime"]]["release"]
if release not in engine["releases"]:
    sys.exit(f"Release {release} is not pinned in config/engines/gufo.json")
configured = [item for item in linux["runtimes"].values() if item["release"] == release]
binary = configured[0]["binary"] if configured else f"runtime/linux/gufo-{release}/bin/gufo"
print(engine["repository"])
print(engine["releases"][release]["commit"])
print(release.removeprefix("v"))
print(pathlib.PurePosixPath(binary).parent.parent)
EOF
)"
readarray -t upstream <<<"$pinned"
repository="${upstream[0]}" commit="${upstream[1]}" version="${upstream[2]}"
prefix="$project_root/${upstream[3]}"

source_dir="$project_root/runtime/linux/source/gufo"
mkdir -p "$project_root/runtime/linux/source"
[[ -d "$source_dir" ]] || git clone "$repository" "$source_dir"
if [[ -n "$(git -C "$source_dir" status --porcelain)" ]]; then
  echo 'Source checkout has local changes; inspect it before building.' >&2
  exit 1
fi
if [[ "$(git -C "$source_dir" rev-parse HEAD 2>/dev/null)" != "$commit" ]]; then
  git -C "$source_dir" fetch --tags origin
  git -C "$source_dir" checkout --detach "$commit"
fi
echo "Building Gufo v$version (${commit:0:10}) into ${prefix#"$project_root"/}"

if [[ "$mode" == --native ]]; then
  if [[ -L "$prefix" ]]; then
    echo 'The install prefix is a Nix symlink; preserve it before using a native build.' >&2
    exit 1
  fi
  build_dir="$project_root/runtime/linux/build/gufo-native-$version"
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
    -DGUFO_RELEASE_VERSION="$version" \
    -DGUFO_REVISION="${commit:0:7}" -DCMAKE_INSTALL_PREFIX="$prefix" \
    "${compiler_args[@]}"
  cmake --build "$build_dir" --parallel "${GUFO_BUILD_JOBS:-4}"
  cmake --install "$build_dir"
else
  nix --extra-experimental-features 'nix-command flakes' build \
    "$source_dir#release" --out-link "$prefix"
fi
"$prefix/bin/gufo" diagnose
