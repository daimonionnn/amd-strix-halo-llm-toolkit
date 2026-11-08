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
  python3 - <<'PY'
import os
from pathlib import Path

for device in [Path('/dev/kfd'), *Path('/dev/dri').glob('renderD*')]:
    print(f'{device}: readable={os.access(device, os.R_OK)} writable={os.access(device, os.W_OK)}')
for device in sorted(Path('/sys/class/drm').glob('card[0-9]*/device')):
    vendor = device / 'vendor'
    if not vendor.is_file() or vendor.read_text().strip() != '0x1002':
        continue
    for name in ('mem_info_vram_total', 'mem_info_vram_used', 'mem_info_gtt_total', 'mem_info_gtt_used'):
        path = device / name
        try:
            size = int(path.read_text())
            print(f'{path}: {size} bytes ({size / 1024**3:.2f} GiB)')
        except (OSError, ValueError):
            print(f'{path}: unavailable')
PY
  printf '\nAMDGPU memory parameters (read only):\n'
  for parameter in /sys/module/amdttm/parameters/* /sys/module/ttm/parameters/*; do
    if [[ -r "$parameter" && -f "$parameter" ]]; then
      printf '%s: ' "$parameter"
      cat "$parameter" || true
    fi
  done
} | tee "$project_root/logs/linux/host-diagnose.txt"
if command -v rocminfo >/dev/null; then
  rocminfo > "$project_root/logs/linux/rocminfo.txt" 2>&1 || true
fi
if [[ -x "$project_root/runtime/linux/gufo/bin/gufo" ]]; then
  "$project_root/runtime/linux/gufo/bin/gufo" diagnose | tee "$project_root/logs/linux/gufo-diagnose.txt"
fi
