#!/usr/bin/env bash
# Ubuntu-native user-space ROCm and build tools; no DKMS or boot changes.
set -euo pipefail
source /etc/os-release
if [[ "$ID" != ubuntu || "$VERSION_ID" != 26.10 ]]; then
  echo 'This package selection is for Ubuntu 26.10; inspect dependencies on other releases.' >&2
  exit 1
fi
sudo apt-get install --no-install-recommends \
  build-essential cmake ninja-build pkg-config hipcc-rocm rocminfo \
  libamdhip64-dev libhipblas-dev libhipblaslt-dev librocblas-dev \
  libhipcub-dev librocprim-dev librocwmma-dev \
  libicu-dev libcurl4-openssl-dev libssl-dev libpng-dev libjpeg-dev libwebp-dev \
  libsndfile1-dev libsoxr-dev libavformat-dev libavcodec-dev libavutil-dev \
  libswscale-dev ffmpeg
