#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$project_root/logs/linux"
{
  date -u +%FT%TZ
  uname -a
  cat /etc/os-release
  id
  free -h
  printf '\nKernel command line:\n'
  cat /proc/cmdline
  printf '\nGPU device access:\n'
  ls -l /dev/kfd /dev/dri/renderD* 2>/dev/null || true
  printf '\nAMDGPU memory parameters (read only):\n'
  for parameter in /sys/module/amdttm/parameters/* /sys/module/ttm/parameters/*; do
    if [[ -r "$parameter" && -f "$parameter" ]]; then
      printf '%s: ' "$parameter"
      cat "$parameter" || true
    fi
  done
} | tee "$project_root/logs/linux/host-diagnose.txt"
if [[ -x "$project_root/runtime/linux/gufo/bin/gufo" ]]; then
  "$project_root/runtime/linux/gufo/bin/gufo" diagnose | tee "$project_root/logs/linux/gufo-diagnose.txt"
fi
