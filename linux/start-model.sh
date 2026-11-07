#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
profile_args=()
args=("$@")
for ((index=0; index<${#args[@]}; index++)); do
  case "${args[index]}" in
    --profile) profile_args=(--profile "${args[index+1]:?Missing profile value}") ;;
    --profile=*) profile_args=(--profile "${args[index]#--profile=}") ;;
  esac
done
log_file="$(python3 "$project_root/common/toolkit.py" show --platform linux "${profile_args[@]}" --field log_file)"
mkdir -p "$(dirname -- "$project_root/$log_file")"
exec > >(tee -a "$project_root/$log_file") 2>&1
exec python3 "$project_root/common/toolkit.py" serve --platform linux "$@"
