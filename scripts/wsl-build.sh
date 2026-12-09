#!/usr/bin/env bash
# Linux build inside WSL (or any Linux): a self-contained venv with TheRock ROCm wheels, then scripts/build-linux.sh.
# QRX_DATA puts the venv, build tree, pip cache and temp files elsewhere (e.g. /mnt/e/qwen4rx-data to keep them off
# the WSL disk image). Note: WSL exposes no /dev/kfd, so the engine compiles there but needs native Linux to run.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
if [ -n "${QRX_DATA:-}" ]; then   # then run qwen4rx.py with QRX_VENV=$QRX_DATA/rocm QRX_BUILD=$QRX_DATA/build
  D="$QRX_DATA"; export VENV="${VENV:-$D/rocm}" BUILD_DIR="${BUILD_DIR:-$D/build}"
else                             # build-linux.sh's defaults, where qwen4rx.py looks
  D="$ROOT/toolchain"; export VENV="${VENV:-$ROOT/toolchain/rocm-linux}"
fi
mkdir -p "$D/tmp" "$D/pip-cache"
export TMPDIR="$D/tmp" PIP_CACHE_DIR="$D/pip-cache"
echo "== $(uname -sr)"
echo "== $(. /etc/os-release; echo "$PRETTY_NAME")  python: $(python3 --version 2>&1)  cores: $(nproc)"
if [ ! -x "$VENV/bin/pip" ]; then
  if python3 -c "import ensurepip" 2>/dev/null; then
    python3 -m venv "$VENV"
  else   # no python3-venv package: make the venv bare and bootstrap pip into it
    python3 -m venv --without-pip "$VENV"
    curl -fsSL https://bootstrap.pypa.io/get-pip.py -o "$D/get-pip.py"
    "$VENV/bin/python" "$D/get-pip.py" --no-warn-script-location
  fi
fi
"$VENV/bin/pip" --version
ls -l /dev/kfd /dev/dxg 2>&1 || true
bash "$HERE/build-linux.sh"
