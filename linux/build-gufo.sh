#!/usr/bin/env bash
# Explicit Nix build. Does not install drivers or change kernel/firmware settings.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
command -v nix >/dev/null || { echo 'Nix is required; see linux/README.md.' >&2; exit 1; }
source_dir="$project_root/runtime/linux/source/gufo"
readarray -t upstream < <(python3 - "$project_root" <<'PY'
import json, pathlib, sys
c = json.loads((pathlib.Path(sys.argv[1]) / 'config/engines/gufo.json').read_text())['upstream']
print(c['repository'])
print(c['commit'])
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
nix --extra-experimental-features 'nix-command flakes' build \
  "$source_dir#release" --out-link "$project_root/runtime/linux/gufo"
"$project_root/runtime/linux/gufo/bin/gufo" diagnose
