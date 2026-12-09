#!/usr/bin/env bash
# Build Strata's HIP engine for Qwen4-35B-A3B (q4_lite geometry) for the RX 9070 / 9070 XT (gfx1201) on Linux.
# ROCm comes from AMD's TheRock wheels in a private venv (toolchain/rocm), as Strata's Linux rx9070 package does.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/strata"
VENV="${VENV:-$ROOT/toolchain/rocm-linux}"        # not toolchain/rocm: that is the Windows venv when one checkout serves both
BUILD_DIR="${BUILD_DIR:-$ROOT/build/linux-gfx1201}"
export CMAKE_BUILD_PARALLEL_LEVEL="${JOBS:-$(nproc)}"
ARCHS="${ARCHS:-gfx1201}"
ROCM_VERSION="${ROCM_VERSION:-7.10.0a20251120}"   # Strata's Linux rx9070 package (docs/AMD_HIP.md)

if [ ! -x "$VENV/bin/python" ]; then python3 -m venv "$VENV"; fi
if [ ! -f "$VENV/.rocm-$ROCM_VERSION" ]; then
  "$VENV/bin/pip" install --index-url https://rocm.nightlies.amd.com/v2/gfx120X-all/ "rocm[libraries,devel]==$ROCM_VERSION"
  "$VENV/bin/pip" install cmake ninja numpy gguf sentencepiece regex jinja2 pillow psutil zstandard
  touch "$VENV/.rocm-$ROCM_VERSION"
fi
R="$("$VENV/bin/rocm-sdk" path --root)"
export PATH="$VENV/bin:$R/bin:$R/lib/llvm/bin:$PATH"
export HIP_PLATFORM=amd   # TheRock's hip-config.cmake stops with "Unexpected HIP_PLATFORM:" when this is unset
{
  # -I$R/include: the wheels keep hipblas/hipblas.h there, and Strata's hip_compat headers include it directly
  cmake -G Ninja -S "$SRC/engine" -B "$BUILD_DIR" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_HIP_FLAGS="-I$R/include" -DCMAKE_CXX_FLAGS="-I$R/include" \
    -DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF -DSTRATA_BUILD_TESTS=OFF -DSTRATA_BUILD_SPLIT=OFF \
    -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_GEOMETRY=q4_lite \
    -DCMAKE_HIP_ARCHITECTURES="$ARCHS" -DGPU_TARGETS="$ARCHS" \
    -DCMAKE_C_COMPILER="$R/lib/llvm/bin/clang" -DCMAKE_CXX_COMPILER="$R/lib/llvm/bin/clang++" \
    -DCMAKE_HIP_COMPILER="$R/lib/llvm/bin/clang++" -DCMAKE_HIP_COMPILER_ROCM_ROOT="$R" \
    -DCMAKE_PREFIX_PATH="$R" ${QRX_CMAKE_EXTRA:-}
}
cmake --build "$BUILD_DIR" --target strata strata-device
echo "BUILD-OK $BUILD_DIR"
