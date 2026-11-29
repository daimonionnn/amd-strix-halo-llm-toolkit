#!/usr/bin/env bash
# Starts the original Unsloth Qwen3.8 Flash-Next (profile flash-next-gufo).
# Accepts the start-model.sh options except --profile.
set -euo pipefail
profile=flash-next-gufo
for arg in "$@"; do
  case "$arg" in
    --profile|--profile=*) echo "This launcher always uses profile $profile; use start-model.sh to choose another." >&2; exit 2 ;;
  esac
done
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/start-model.sh" --profile "$profile" "$@"
